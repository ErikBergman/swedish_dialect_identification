"""Jämför regionala ljudklassificerare på SweDia och undanhållna Klang-talare."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import csv
import hashlib
import io
from pathlib import Path
import shutil
import subprocess
from time import monotonic
from urllib.request import urlopen
import wave

import numpy as np
from scipy.fft import irfft, rfft
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score
from sklearn.preprocessing import StandardScaler

import build_geography as geography
import prepare_swedia as swedia
import train
import train_klang as klang
from training_progress import TrainingProgress
from training_state import fingerprint, read_json, read_snapshot, run_lock, save_checkpoint, write_json


RUN = train.ROOT / "runs/regional-accents-v1"
RATE = 16000
MAX_SECONDS = 20
FOLDS = 3
# Conservative geographic anchors, with transition areas omitted.
REGIONS = {
    "Syd": ("Gotaland", {"Skane": "Bara Bjuv Broby Loderup N_Rorum Ossjo",
                         "Blekinge": "Hallevik Jamshog Torhamn"}, "10 12"),
    "Väst": ("Gotaland", {"Bohuslan": "Karna Orust Skee", "Dalsland": "Bengtsfors Frandefors",
                          "Vastergotland": "Floby Korsberga Torso Ostad Oxaback"}, "14"),
    "Mellansverige": ("Svealand", {"Uppland": "Graso Karsta Nora Skuttunge Villberga",
                                    "Sodermanland": "Lanna Sorunda V_Vingaker",
                                    "Narke": "S_Mellosa Viby",
                                    "Vastmanland": "Haraker Jarnboas Skinnskatteberg"}, "01 03 04 18 19"),
    "Dalarna": ("Svealand", {"Dalarna": "Grangarde Husby Leksand Malung Orsa"}, "20"),
    "Gotland": ("Gotaland", {"Gotland": "Fole Faro Sproge"}, "09"),
    "Norr": ("Norrland", {"Norrbotten": "Nederlulea Kalix Pitea Overkalix",
                          "Vasterbotten": "Burtrask Vindeln Anaset",
                          "Angermanland": "Anundsjo Bjurholm Fjallsjo Kramfors",
                          "Medelpad": "Indal Torp"}, "22 24 25"),
}
LABELS = tuple(REGIONS)
ENCODERS = {
    "whisper": ("openai/whisper-tiny", "169d4a4341b33bc18d8881c4b69c2e104e1cc0af"),
    "kb_whisper": ("KBLab/kb-whisper-tiny", "76d796af43a50fa34321efa562c9b9887a187463"),
}
METHODS = {
    "mfcc": (("mfcc",), False),
    "mfcc_pitch": (("mfcc", "pitch"), False),
    "whisper": (("whisper",), False),
    "kb_whisper": (("kb_whisper",), False),
    "mfcc_plus_klang": (("mfcc",), True),
    "kb_whisper_plus_klang": (("kb_whisper",), True),
}


def swedia_plan():
    rows = []
    for label, (part, provinces, _) in REGIONS.items():
        places = [f"{part}/{province}/{name}" for province, names in provinces.items()
                  for name in names.split()]
        for i, place in enumerate(sorted(places, key=lambda p: fingerprint([42, p]))):
            rows.extend({"id": f"{place}/{category}", "group": place, "category": category,
                         "label": label, "fold": i % FOLDS} for category in swedia.CATEGORIES)
    return rows


def fetch_swedia(row):
    try:
        index_url = swedia.BASE + row["group"] + "/index.html"
        body, _ = swedia.source_request(index_url, 256 * 1024)
        pages = [u for u in swedia.find_links(body, index_url)
                 if u.startswith(swedia.BASE) and u.endswith("/" + row["category"] + ".html")]
        if len(pages) != 1:
            raise ValueError("Saknar entydig talarsida.")
        body, _ = swedia.source_request(pages[0], 256 * 1024)
        links = swedia.find_links(body, pages[0])
        wav = [u for u in links if u.startswith(swedia.BASE) and u.lower().endswith(".wav")]
        mp3 = [u for u in links if u.startswith(swedia.BASE) and u.lower().endswith(".mp3")]
        urls = wav or mp3
        if len(urls) != 1:
            raise ValueError("Saknar entydigt ljudprov.")
        audio, _ = swedia.source_request(urls[0], 8 * 1024**2)
        return row, audio, None
    except (OSError, ValueError) as error:
        return row, None, str(error)


def klang_plan():
    county_labels = {county: label for label, (_, _, counties) in REGIONS.items()
                     for county in counties.split()}
    prefix_labels = defaultdict(set)
    with (geography.DIRECTORY / "locations.csv").open(newline="") as stream:
        for row in csv.DictReader(stream):
            if row["kind"] == "postcode" and row["municipality_code"]:
                prefix_labels[row["key"][:3]].add(county_labels.get(row["municipality_code"][:2]))
    index = read_json(klang.RUN / "index-private.json")
    targets, _ = klang.geography_targets()
    groups = list(klang.eligible_groups(index["groups"], targets))
    rows = [row for _, eligible in groups for row in eligible.values()]
    cached = klang.load_cached_features(klang.RUN, rows, fingerprint(index))
    training, test = klang.split_samples([cached[row["id"]] for row in rows])
    result = {}
    for split, samples in (("train", training), ("test", test)):
        speakers = set()
        counts = Counter()
        for sample in sorted(samples, key=lambda s: fingerprint([42, s["row"]["id"]])):
            row = sample["row"]
            labels = prefix_labels[row["region"]]
            label = next(iter(labels)) if len(labels) == 1 else None
            if not label or row["speaker"] in speakers or (split == "train" and counts[label] >= 30):
                continue
            speakers.add(row["speaker"])
            counts[label] += 1
            result[row["id"]] = {"id": row["id"], "group": row["speaker"], "label": label,
                                 "split": split, "sha256": sample["audio_sha256"]}
    return result, groups


def fetch_klang(plan, groups, pending):
    import pyarrow.parquet as pq

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg krävs för Klang.")
    for shard, (path, size) in enumerate(klang.SHARDS):
        if not any(row["id"] in pending for g, rows in groups if g["shard"] == shard for row in rows.values()):
            continue
        # Each of the three pinned files is smaller than 125 MB. Keep one at a time in RAM.
        with urlopen(klang.RemoteParquet(shard).url, timeout=55) as response:
            payload = response.read(size + 1)
        if len(payload) != size:
            raise OSError(f"Klang-filen {path} har oväntad storlek.")
        with pq.ParquetFile(io.BytesIO(payload)) as parquet:
            for group, rows in groups:
                if group["shard"] != shard:
                    continue
                selected = {offset: row for offset, row in rows.items() if row["id"] in pending}
                if not selected:
                    continue
                table = parquet.read_row_group(group["group"], columns=["id", "audio"], use_threads=False)
                for offset, row in selected.items():
                    item = table["audio"][offset].as_py()
                    audio = klang.decode_flac(item["bytes"], ffmpeg)
                    record = plan[row["id"]]
                    if table["id"][offset].as_py() != row["id"] or digest(audio) != record["sha256"]:
                        raise ValueError("Klang-ljudet avviker från det låsta indexet.")
                    yield record, audio, None


def digest(content):
    return hashlib.sha256(content).hexdigest()


def signal_for(audio):
    try:
        samples = train.decode_audio(audio)
    except (ValueError, wave.Error, EOFError):
        decoded = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", "pipe:0",
                                  "-t", str(MAX_SECONDS), "-ac", "1", "-ar", str(RATE),
                                  "-f", "f32le", "pipe:1"], input=audio, capture_output=True,
                                 check=True, timeout=20).stdout
        samples = np.frombuffer(decoded, dtype="<f4")
    if len(samples) < 2 * RATE:
        raise ValueError("Ljudprovet är kortare än två sekunder.")
    return samples[:MAX_SECONDS * RATE]


def mfcc_features(samples):
    wavfile = io.BytesIO()
    with wave.open(wavfile, "wb") as wav:
        wav.setparams((1, 2, RATE, 0, "NONE", ""))
        wav.writeframes(np.rint(np.clip(samples * 32768, -32768, 32767)).astype("<i2").tobytes())
    return train.extract_features(wavfile.getvalue()).mean(axis=0)


def pitch_features(samples):
    frames = np.lib.stride_tricks.sliding_window_view(samples, 1024)[::320].copy()
    frames -= frames.mean(axis=1, keepdims=True)
    windowed = frames * np.hanning(frames.shape[1])
    autocorrelation = irfft(np.abs(rfft(windowed, n=2048))**2)
    # Choose the first strong local peak in the 65–400 Hz vocal pitch range.
    minimum_lag, maximum_lag = RATE // 400, RATE // 65
    period = autocorrelation[:, minimum_lag:maximum_lag + 1]
    period /= np.maximum(autocorrelation[:, :1], 1e-12)
    peaks = np.pad((period[:, 1:-1] > period[:, :-2]) & (period[:, 1:-1] >= period[:, 2:]),
                   ((0, 0), (1, 1)))
    strong = peaks & (period >= np.maximum(0.55, 0.9 * period.max(axis=1, keepdims=True)))
    voiced = strong.any(axis=1) & (frames.std(axis=1) > 0.008)
    pitch = 12 * np.log2(RATE / (minimum_lag + strong.argmax(axis=1)))
    if voiced.sum() < 8:
        return np.zeros(6)
    pitch -= np.median(pitch[voiced])
    deltas = np.diff(pitch)[voiced[1:] & voiced[:-1]]
    return np.array([voiced.mean(), np.std(pitch[voiced]), *np.percentile(pitch[voiced], [10, 90]),
                     np.mean(np.abs(deltas)) if deltas.size else 0,
                     np.mean(np.abs(deltas) >= 1) if deltas.size else 0])


class Encoders:
    def __init__(self, device):
        import torch
        from transformers import WhisperFeatureExtractor, WhisperModel

        torch.set_num_threads(4)
        self.torch = torch
        self.device = device
        self.models = {}
        for name, (repo, revision) in ENCODERS.items():
            processor = WhisperFeatureExtractor.from_pretrained(repo, revision=revision)
            model = WhisperModel.from_pretrained(repo, revision=revision, use_safetensors=True)
            self.models[name] = processor, model.encoder.to(device).eval()

    def features(self, waveforms):
        with self.torch.inference_mode():
            rows = [dict() for _ in waveforms]
            for name, (processor, model) in self.models.items():
                inputs = processor(waveforms, sampling_rate=RATE, return_tensors="pt").input_features
                hidden = model(inputs.to(self.device)).last_hidden_state.cpu().numpy()
                for output, frames, samples in zip(rows, hidden, waveforms, strict=True):
                    audio_frames = frames[: (len(samples) + 319) // 320]
                    output[name] = np.concatenate((audio_frames.mean(axis=0), audio_frames.std(axis=0)))
        return rows


def extract(source, plan, fetch, device):
    root = RUN / source
    binding = fingerprint([source, plan, ENCODERS, digest(Path(__file__).read_bytes())])
    root.mkdir(parents=True, exist_ok=True)

    def path(row):
        return root / (fingerprint(row["id"]) + ".bin")

    saved = set()
    for row in plan:
        if path(row).is_file():
            if read_snapshot(path(row))["binding"] != binding:
                raise ValueError(f"{source}: sparade features tillhör en annan körplan.")
            saved.add(row["id"])
    pending = {row["id"] for row in plan} - saved
    if pending:
        encoders = Encoders(device)
        with TrainingProgress(len(plan), description=f"Ljudfeatures {source}", saved=len(saved)) as progress:
            started = monotonic()
            batch = []
            for row, audio, error in fetch(pending):
                if error:
                    save_checkpoint(path(row), {"binding": binding, "row": row, "error": error})
                    progress.advance(batch_seconds=monotonic() - started)
                    started = monotonic()
                    continue
                batch.append((row, digest(audio), signal_for(audio)))
                if len(batch) == 4:
                    commit_batch(batch, encoders, binding, path, progress, started)
                    batch.clear()
                    started = monotonic()
            if batch:
                commit_batch(batch, encoders, binding, path, progress, started)
    return [read_snapshot(path(row)) for row in plan]


def commit_batch(batch, encoders, binding, path, progress, started):
    encoded = encoders.features([samples for _, _, samples in batch])
    for (row, sha, samples), features in zip(batch, encoded, strict=True):
        features.update(mfcc=mfcc_features(samples), pitch=pitch_features(samples))
        if any(not np.isfinite(value).all() for value in features.values()):
            raise ValueError("Icke-finita ljudfeatures.")
        save_checkpoint(path(row), {"binding": binding, "row": row, "audio_sha256": sha, "features": features})
        progress.advance(batch_seconds=(monotonic() - started) / len(batch))


def labels(rows):
    return np.array([entry["row"]["label"] for entry in rows])


def matrix(rows, names):
    return np.stack([np.concatenate([row["features"][name] for name in names]) for row in rows])


def predict(training, weak, test, names):
    strong_labels, weak_labels = labels(training), labels(weak)
    strong_counts, weak_counts = Counter(strong_labels), Counter(weak_labels)
    weights = [len(training) / (len(LABELS) * strong_counts[label]) for label in strong_labels]
    # For each class, the extra examples together carry 25% of its strong-example weight.
    weights.extend(0.25 * len(training) / (len(LABELS) * weak_counts[label]) for label in weak_labels)
    x = matrix(training + weak, names)
    scaler = StandardScaler().fit(x, sample_weight=weights)
    model = LogisticRegression(C=1, max_iter=3000).fit(
        scaler.transform(x), np.concatenate((strong_labels, weak_labels)), sample_weight=weights)
    probabilities = model.predict_proba(scaler.transform(matrix(test, names)))
    return probabilities[:, [list(model.classes_).index(label) for label in LABELS]]


def metrics(expected, predicted):
    confusion = confusion_matrix(expected, predicted, labels=LABELS)
    return {"correct": int(np.trace(confusion)), "clips": len(expected),
            "accuracy": accuracy_score(expected, predicted),
            "balanced_accuracy": balanced_accuracy_score(expected, predicted),
            "macro_f1": f1_score(expected, predicted, labels=LABELS, average="macro", zero_division=0),
            "confusion": confusion.tolist()}


def evaluate(swedia_rows, klang_rows):
    errors = [row["row"]["id"] for row in swedia_rows if "error" in row]
    swedia_rows = [row for row in swedia_rows if "features" in row]
    weak = [row for row in klang_rows if row["row"]["split"] == "train"]
    external = [row for row in klang_rows if row["row"]["split"] == "test"]
    if len({row["audio_sha256"] for row in swedia_rows + klang_rows}) != len(swedia_rows + klang_rows):
        raise ValueError("Exakta ljudduplikat i försöksunderlaget.")
    labels_in = labels(swedia_rows)
    labels_out = labels(external)
    folds = np.array([row["row"]["fold"] for row in swedia_rows])
    if any(set(labels_in[folds == fold]) != set(LABELS) for fold in range(FOLDS)):
        raise ValueError("Minst ett SweDia-testblock saknar en hel region.")
    if set(labels_out) != set(LABELS):
        raise ValueError("Klangs testunderlag saknar en hel region.")
    results = {}
    with TrainingProgress(FOLDS * (len(METHODS) + 1), description="Regional korsvalidering") as progress:
        for method, config in {"majority": None, **METHODS}.items():
            predicted = np.empty(len(swedia_rows), dtype=labels_in.dtype)
            external_votes = []
            for fold in range(FOLDS):
                started = monotonic()
                training = [row for row, part in zip(swedia_rows, folds, strict=True) if part != fold]
                test = [row for row, part in zip(swedia_rows, folds, strict=True) if part == fold]
                if config:
                    names, use_weak = config
                    probability = predict(training, weak if use_weak else [], test + external, names)
                else:
                    winner = Counter(labels(training)).most_common(1)[0][0]
                    probability = np.tile([label == winner for label in LABELS], (len(test) + len(external), 1))
                predicted[folds == fold] = np.asarray(LABELS)[probability[:len(test)].argmax(axis=1)]
                external_votes.append(probability[len(test):])
                progress.advance(batch_seconds=monotonic() - started)
            votes = np.asarray(LABELS)[np.mean(external_votes, axis=0).argmax(axis=1)]
            results[method] = {"swedia": metrics(labels_in, predicted), "klang": metrics(labels_out, votes)}
    return {"labels": LABELS, "swedia_clips": dict(Counter(labels_in)),
            "swedia_places": {label: len({r["row"]["group"] for r in swedia_rows
                                        if r["row"]["label"] == label}) for label in LABELS},
            "swedia_missing": errors, "klang_train": dict(Counter(labels(weak))),
            "klang_test": dict(Counter(labels_out)), "models": ENCODERS, "results": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default="cpu", choices=("cpu", "mps", "cuda"))
    args = parser.parse_args()
    with run_lock(RUN):
        strong_plan = swedia_plan()
        with ThreadPoolExecutor(max_workers=5) as workers:
            strong = extract("swedia", strong_plan,
                             lambda pending: workers.map(fetch_swedia, (r for r in strong_plan if r["id"] in pending)),
                             args.device)
        weak_plan, groups = klang_plan()
        weak = extract("klang", list(weak_plan.values()),
                       lambda pending: fetch_klang(weak_plan, groups, pending), args.device)
        report = evaluate(strong, weak)
        write_json(RUN / "report.json", report)
        print(RUN / "report.json", flush=True)


if __name__ == "__main__":
    main()
