#!/usr/bin/env python3
"""Återupptagbar privat forskningspilot: fyra orter, MFCC och SGD."""

import argparse
from contextlib import nullcontext
from datetime import datetime
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import subprocess
import sys
from time import monotonic

import numpy as np
import scipy
from scipy.fft import dct
from scipy.signal import resample_poly
import sklearn
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.preprocessing import StandardScaler
import wave
from zoneinfo import ZoneInfo

from prepare_swedia import discover, ensure_object, run_rclone
from stream_poc import stream_object
from training_progress import TrainingProgress, training_source_digest
from training_state import (CorruptCheckpoint, check_space, fingerprint,
                            load_checkpoint, read_snapshot, run_lock,
                            save_checkpoint, write_json)

ROOT = Path(__file__).resolve().parents[1]
FEATURE_CONFIG = {"version": "mfcc-v1", "sample_rate": 16000, "window_seconds": 10,
                  "minimum_seconds": 2, "frame_samples": 400, "hop_samples": 160,
                  "fft_samples": 512, "mel_bands": 40, "cepstra": 13,
                  "summary": "mean-and-standard-deviation"}
TRAIN_CONFIG = {"version": "sgd-v1", "epochs": 30, "batch_size": 8, "seed": 42,
                "loss": "log_loss", "alpha": 0.001, "eta0": 0.01}


class StopRequested(BaseException):
    pass


def stop_handler(signum, frame):
    raise StopRequested()


def software_binding():
    names = ("train.py", "training_state.py", "prepare_swedia.py", "stream_poc.py")
    return {"python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__,
            "sklearn": sklearn.__version__, "source_sha256": fingerprint({
                name: training_source_digest(Path(__file__).parent / name)
                for name in names})}


def validate_manifest(manifest):
    records = manifest["records"]
    ids, group_splits, labels = set(), {}, {}
    for record in records:
        if record["id"] in ids:
            raise ValueError("Dubblerat klipp-ID i manifestet.")
        ids.add(record["id"])
        split = record["split"]
        if split not in ("train", "validation", "test"):
            raise ValueError("Ogiltig split.")
        for key in ("speaker_group", "recording_group"):
            group = (key, record[key])
            if group in group_splits and group_splits[group] != (split, record["label"]):
                raise ValueError("Talare eller inspelning läcker mellan splitar/klasser.")
            group_splits[group] = (split, record["label"])
        labels.setdefault(record["label"], set()).add(split)
    if len(labels) < 2 or any(s != {"train", "validation", "test"} for s in labels.values()):
        raise ValueError("Varje klass måste ha träning, validering och test med separata grupper.")


def decode_audio(content):
    with wave.open(io.BytesIO(content), "rb") as audio:
        if audio.getsampwidth() != 2 or audio.getcomptype() != "NONE" or audio.getnchannels() not in (1, 2):
            raise ValueError("Endast 16-bitars PCM WAV med en eller två kanaler stöds.")
        rate, count, channels = audio.getframerate(), audio.getnframes(), audio.getnchannels()
        if not 8000 <= rate <= 48000 or not 2 <= count / rate <= 180:
            raise ValueError("Oväntad samplingsfrekvens eller längd utanför 2–180 s.")
        frames = audio.readframes(count)
        if len(frames) != count * channels * 2:
            raise ValueError("Trunkerad WAV.")
    samples = np.frombuffer(frames, dtype="<i2").astype(np.float32).reshape(-1, channels).mean(axis=1) / 32768
    if rate != 16000:
        divisor = math.gcd(rate, 16000)
        samples = resample_poly(samples, 16000 // divisor, rate // divisor).astype(np.float32)
    return samples


def extract_features(content):
    samples = decode_audio(content)
    n_fft, hop, frame = 512, 160, 400
    mel_edges = np.linspace(0, 2595 * np.log10(1 + 8000 / 700), 42)
    hz_edges = 700 * (10**(mel_edges / 2595) - 1)
    bins = np.arange(n_fft // 2 + 1) * 16000 / n_fft
    filters = np.maximum(0, np.minimum(
        (bins[None, :] - hz_edges[:-2, None]) / (hz_edges[1:-1] - hz_edges[:-2])[:, None],
        (hz_edges[2:, None] - bins[None, :]) / (hz_edges[2:] - hz_edges[1:-1])[:, None]))
    result = []
    for offset in range(0, len(samples), 160000):
        segment = samples[offset:offset + 160000]
        if len(segment) < 32000:
            continue
        segment = segment - segment.mean()
        segment = np.append(segment[0], segment[1:] - 0.97 * segment[:-1])
        frames = np.lib.stride_tricks.sliding_window_view(segment, frame)[::hop]
        spectrum = np.abs(np.fft.rfft(frames * np.hamming(frame), n=n_fft))**2 / n_fft
        energy = np.maximum(spectrum @ filters.T, 1e-10)
        cepstra = dct(np.log(energy), type=2, axis=1, norm="ortho")[:, :13]
        result.append(np.concatenate((cepstra.mean(axis=0), cepstra.std(axis=0))))
    features = np.asarray(result, dtype=np.float32)
    if features.ndim != 2 or features.shape[1] != 26 or not np.isfinite(features).all():
        raise ValueError("Inga giltiga MFCC-fönster.")
    return features


def prepare_features(manifest, directory, *, object_provider=ensure_object, reader=stream_object):
    validate_manifest(manifest)
    directory = Path(directory)
    cache = []
    for index, record in enumerate(manifest["records"], 1):
        check_space(directory)
        obj = object_provider(record, directory)
        binding = fingerprint({"record": record, "object": obj, "features": FEATURE_CONFIG,
                               "software": software_binding()})
        path = directory / "features" / (record["id"] + ".bin")
        saved = None
        if path.exists():
            try:
                saved = read_snapshot(path)
            except CorruptCheckpoint:
                print(f"Återskapar skadad featurefil {index}.", flush=True)
        if saved is not None and saved.get("binding") != binding:
            raise ValueError("Featurekonfiguration/källa har ändrats; välj en ny arbetskatalog.")
        if saved is None:
            content, _ = reader(obj["remote"], obj["bytes"])
            if hashlib.sha256(content).hexdigest() != obj["sha256"]:
                raise ValueError("Fjärrljudets SHA-256 avviker. Inga features sparade.")
            saved = {"binding": binding, "features": extract_features(content),
                     "audio_sha256": obj["sha256"], "record": record}
            # En färdig fil är ett eget beständigt delsteg.
            save_checkpoint(path, saved)
            del content
        cache.append(saved)
        print(f"Features klara: {index}/{len(manifest['records'])}", flush=True)
    hashes = [item["audio_sha256"] for item in cache]
    if len(hashes) != len(set(hashes)):
        raise ValueError("Exakta ljuddubbletter upptäckta; utred innan träning.")
    return cache


def training_arrays(cache):
    result = {}
    for split in ("train", "validation", "test"):
        subset = [item for item in cache if item["record"]["split"] == split]
        result[split] = (np.concatenate([item["features"] for item in subset]),
                         np.concatenate([np.repeat(item["record"]["label"], len(item["features"])) for item in subset]))
    return result


def batch_count(cache, config):
    windows = sum(len(item["features"]) for item in cache if item["record"]["split"] == "train")
    return config["epochs"] * math.ceil(windows / config["batch_size"])


def train_batches(cache, directory, *, config=None, after_commit=None, max_new_batches=None, progress=None):
    config = dict(TRAIN_CONFIG if config is None else config)
    directory = Path(directory)
    path = directory / "checkpoint.bin"
    binding = fingerprint({"features": [item["binding"] for item in cache],
                           "training": config, "software": software_binding()})
    arrays = training_arrays(cache)
    train_x, train_y = arrays["train"]
    classes = np.unique(train_y)
    if path.exists() or path.with_name(path.name + ".previous").exists():
        state = load_checkpoint(path)
        if state["binding"] != binding:
            raise ValueError("Data, kod, beroenden eller inställningar har ändrats. Använd en ny körkatalog.")
        print(f"Återupptar efter {state['step']} sparade batcher.", flush=True)
    else:
        state = {"binding": binding, "epoch": 0, "offset": 0, "step": 0,
                 "scaler": StandardScaler().fit(train_x),
                 "model": SGDClassifier(loss=config["loss"], alpha=config["alpha"],
                    eta0=config["eta0"], learning_rate="constant", random_state=config["seed"],
                    shuffle=False), "config": config}
        save_checkpoint(path, state)
    scaled = state["scaler"].transform(train_x)
    new_batches = 0
    indicator = TrainingProgress(batch_count(cache, config)) if progress is None else nullcontext(progress)
    with indicator as display:
        display.advance(saved=state["step"])
        while state["epoch"] < config["epochs"]:
            epoch = state["epoch"]
            order = np.random.default_rng(config["seed"] + epoch).permutation(len(train_x))
            while state["offset"] < len(order):
                started = monotonic()
                start = state["offset"]
                batch = order[start:start + config["batch_size"]]
                state["model"].partial_fit(scaled[batch], train_y[batch], classes=classes)
                state["offset"] += len(batch)
                state["step"] += 1
                if state["offset"] == len(order):
                    state["epoch"], state["offset"] = epoch + 1, 0
                # Modell, optimerarens räknare och nästa position sparas tillsammans.
                save_checkpoint(path, state)
                new_batches += 1
                if after_commit:
                    after_commit(state)
                display.advance(batch_seconds=monotonic() - started)
                if max_new_batches is not None and new_batches >= max_new_batches:
                    return state, arrays
                if state["epoch"] != epoch:
                    break
    return state, arrays


def evaluate(state, arrays, cache):
    model, scaler = state["model"], state["scaler"]
    report = {"status": "complete", "checkpoint_binding": state["binding"],
              "training_steps": state["step"], "feature_config": FEATURE_CONFIG,
              "training_config": state["config"], "software": software_binding(),
              "limitations": ["only_four_source_speakers_per_town", "source_locality_not_verified_upbringing",
                              "interviewer_not_diarized", "exploratory_not_product_accuracy"], "splits": {}}
    train_labels, counts = np.unique(arrays["train"][1], return_counts=True)
    majority = train_labels[np.argmax(counts)]
    for split in ("validation", "test"):
        x, y = arrays[split]
        predicted = model.predict(scaler.transform(x))
        items = [item for item in cache if item["record"]["split"] == split]
        person_true, person_predicted = [], []
        # Varje källperson får samma vikt oavsett antal fönster.
        for item in items:
            scores = model.predict_proba(scaler.transform(item["features"])).mean(axis=0)
            person_predicted.append(model.classes_[np.argmax(scores)])
            person_true.append(item["record"]["label"])
        report["splits"][split] = {"windows": len(y), "speaker_groups": len(items),
            "window_accuracy": accuracy_score(y, predicted),
            "speaker_accuracy": accuracy_score(person_true, person_predicted),
            "speaker_macro_f1": f1_score(person_true, person_predicted, labels=model.classes_, average="macro", zero_division=0),
            "majority_speaker_accuracy": accuracy_score(person_true, np.repeat(majority, len(items))),
            "class_order": model.classes_.tolist(),
            "speaker_confusion_matrix": confusion_matrix(person_true, person_predicted, labels=model.classes_).tolist()}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=ROOT / "runs" / "swedia-four-towns-v1")
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--max-new-batches", type=int,
                        help="Avsluta efter detta antal nya sparade batcher; samma kommando utan flaggan fortsätter")
    args = parser.parse_args()
    directory = args.run_dir.resolve()
    if not directory.is_relative_to(ROOT / "runs"):
        parser.error("Arbetskatalogen måste ligga under projektets Git-ignorerade runs/.")
    if args.max_new_batches is not None and args.max_new_batches < 1:
        parser.error("--max-new-batches måste vara positivt.")
    if args.status:
        report = directory / "report.json"
        checkpoint = directory / "checkpoint.bin"
        if report.exists():
            print(f"Klar. Rapport: {report}")
        elif checkpoint.exists():
            state = load_checkpoint(checkpoint)
            print(f"Sparade batcher: {state['step']}; nästa epoch: {state['epoch']+1}")
        else:
            print("Förberedelser ej klara; samma startkommando fortsätter dem.")
        return
    for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, stop_handler)
    try:
        with run_lock(directory):
            check_space(directory)
            revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                                      capture_output=True, check=True).stdout.strip()
            write_json(directory / "journal.json", {"git_commit_at_launch": revision,
                "launched_at": datetime.now(ZoneInfo("Europe/Stockholm")).isoformat(),
                "software": software_binding(), "arguments": sys.argv,
                "features": FEATURE_CONFIG, "training": TRAIN_CONFIG})
            print("Privat SweDia-forskningspilot: 4 orter, 16 talprov, inga koordinater.", flush=True)
            manifest = discover(directory)
            if any(not (directory / "objects" / (r["id"] + ".json")).exists() for r in manifest["records"]):
                quota = json.loads(run_rclone(["about", "dialects_app_storage:", "--json"]))
                if quota.get("free", 0) < 64 * 1024**2:
                    raise RuntimeError("Koofr har mindre än 64 MiB ledigt.")
            cache = prepare_features(manifest, directory)
            scale = 1 if sys.platform == "darwin" else 1024
            rss_bound = scale * (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss +
                                 resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
            write_json(directory / "resources.json", {"rss_upper_bound_bytes": rss_bound,
                "audio_cache_bytes": 0, "source_audio_bytes": sum(r["bytes"] for r in manifest["records"])})
            if rss_bound > 512 * 1024**2:
                raise RuntimeError("Uppmätt RSS-övre gräns överstiger pilotmålet 512 MiB.")
            if args.prepare_only:
                print("Förberedelser klara. Startkommandot kan nu träna utan ny ljudhämtning.")
                return
            state, arrays = train_batches(cache, directory, max_new_batches=args.max_new_batches)
            if state["epoch"] < state["config"]["epochs"]:
                print("Kontrollkörningen är sparad. Kör startkommandot utan --max-new-batches för att fortsätta.")
                return
            report = evaluate(state, arrays, cache)
            write_json(directory / "report.json", report)
            print(f"Träningen är klar. Modell/checkpoint: {directory / 'checkpoint.bin'}", flush=True)
            print(f"Resultat och begränsningar: {directory / 'report.json'}", flush=True)
    except StopRequested:
        print("\nAvbrutet. Kör samma kommando igen; högst pågående fil eller batch görs om.", flush=True)
        raise SystemExit(130)


if __name__ == "__main__":
    main()
