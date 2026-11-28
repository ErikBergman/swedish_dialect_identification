"""Jämför ett litet födelseortsmärkt RixVox-tillskott på det regionala testet."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import io
import random
import shutil
from time import monotonic
from urllib.request import urlopen

import numpy as np

import audit_rixvox
import benchmark_regional_accents as benchmark
import build_geography as geography
import index_rixvox
import rixvox_local
from training_progress import TrainingProgress
from training_state import fingerprint, read_json, read_snapshot, run_lock, write_json


RUN = benchmark.RUN / "rixvox-pilot"
PER_REGION = 4
MAX_SHARDS = 6
MAX_GROUPS = 8
AFTER = "2004-01-01"


def birthplace_labels():
    county_labels = {county: label for label, (_, _, counties) in benchmark.REGIONS.items()
                     for county in counties.split()}
    places, _ = audit_rixvox.load_places()
    records = defaultdict(set)
    source = index_rixvox.SWERIK.rsplit("/", 1)[0] + "/place_of_birth.csv"
    with urlopen(source, timeout=30) as response:
        content = response.read(2 * 1024**2 + 1)
    if len(content) > 2 * 1024**2:
        raise ValueError("SWERIK:s födelseortsfil överskrider 2 MiB.")
    for row in csv.DictReader(io.StringIO(content.decode("utf-8-sig"))):
        records[row["person_id"]].add(geography.place_key(row["place"]))
    labels = {}
    for speaker, riksdagen in index_rixvox.load_swerik_pairs():
        births = records.get(speaker, set())
        if len(births) == 1:
            key = next(iter(births)).removesuffix(" församling")
            regions = {county_labels.get(row["municipality_code"][:2]) for row in places.get(key, [])}
            labels[riksdagen] = labels.get(riksdagen, set()) | regions
    return {person: next(iter(regions)) for person, regions in labels.items()
            if len(regions) == 1 and None not in regions}


def coverage(shards):
    regions = defaultdict(set)
    for pairs in shards:
        for person, label in pairs.items():
            regions[label].add(person)
    return sum(min(PER_REGION, len(regions[label])) for label in benchmark.LABELS)


def select_shards(labels):
    options = {}
    for number in index_rixvox.SHARDS:
        if number < 730:
            continue
        index = read_json(index_rixvox.RUN / "shards" / f"{number:04d}.json")
        options[number] = {person: labels[person] for speaker, person, count, _ in index["rows"]
                           if speaker == person and person in labels and count >= 8}
    selected = {}
    while options and len(selected) < MAX_SHARDS and coverage(selected.values()) < PER_REGION * len(benchmark.LABELS):
        index = max(options, key=lambda key: (coverage([*selected.values(), options[key]]), key))
        selected[index] = options.pop(index)
    return selected


def select_audio(parts, labels):
    excluded = {speech for part in parts.values() for speech in part["excluded_speeches"]}
    groups = defaultdict(dict)
    for shard, part in parts.items():
        for row in part["rows"]:
            if row["date"] >= AFTER and row["speech"] not in excluded:
                label = labels[row["person"]]
                key = shard, row["group"]
                previous = groups[key].get(row["person"])
                if previous is None or row["duration_ms"] > previous["duration_ms"]:
                    groups[key][row["person"]] = {**row, "shard": shard, "label": label}
    chosen = {}
    counts = Counter()
    for _ in range(MAX_GROUPS):
        def eligible(group):
            retained = []
            remaining = Counter(counts)
            for speaker, row in sorted(group.items()):
                if speaker not in chosen and remaining[row["label"]] < PER_REGION:
                    retained.append(row)
                    remaining[row["label"]] += 1
            return retained

        candidates = [(len(rows), key, rows) for key, group in groups.items() if (rows := eligible(group))]
        if not candidates:
            break
        _, key, rows = max(candidates, key=lambda item: (item[0], item[1]))
        del groups[key]
        for row in rows:
            key = fingerprint(row)
            chosen[row["person"]] = {**row, "id": key, "split": "train"}
            counts[row["label"]] += 1
    return sorted(chosen.values(), key=lambda row: (row["shard"], row["group"], row["offset"]))


def retrieve(catalogue, items):
    ffmpeg = shutil.which("ffmpeg")
    shard, group = items[0]["shard"], items[0]["group"]
    stream, parquet = rixvox_local.open_file(catalogue[shard])
    with stream, parquet:
        meta = parquet.metadata.row_group(group)
        audio = [meta.column(i) for i in range(meta.num_columns) if meta.column(i).path_in_schema == "audio.bytes"]
        if len(audio) != 1 or max(audio[0].total_compressed_size, audio[0].total_uncompressed_size) > rixvox_local.MAX_AUDIO_GROUP_BYTES:
            raise ValueError("Ljudgruppen överskrider RAM-budgeten.")
        table = parquet.read_row_group(group, columns=["audio", "riksdagen_id", "speech_id"], use_threads=False)
        rows = []
        for row in items:
            offset = row["offset"]
            if (table["riksdagen_id"][offset].as_py(), table["speech_id"][offset].as_py()) != (row["person"], row["speech"]):
                raise ValueError("RixVox-ljudet matchar inte metadataurvalet.")
            wav = rixvox_local.decode_clip(table["audio"][offset].as_py()["bytes"], row["duration_ms"], ffmpeg)
            rows.append((row, wav, None))
        return rows


def fetch(catalogue, plan, pending):
    groups = defaultdict(list)
    for row in plan:
        if row["id"] in pending:
            groups[row["shard"], row["group"]].append(row)
    with ThreadPoolExecutor(max_workers=3) as workers:
        for rows in workers.map(lambda items: retrieve(catalogue, items), groups.values()):
            yield from rows


def evaluate(strong, external, weak, progress):
    results = {}
    for name in ("mfcc", "kb_whisper"):
        all_test, all_predicted, votes = [], [], []
        for fold in range(benchmark.FOLDS):
            started = monotonic()
            training = [row for row in strong if row["row"]["fold"] != fold]
            test = [row for row in strong if row["row"]["fold"] == fold]
            probability = benchmark.predict(training, weak, test + external, (name,))
            all_test.extend(benchmark.labels(test))
            all_predicted.extend(np.asarray(benchmark.LABELS)[probability[:len(test)].argmax(axis=1)])
            votes.append(probability[len(test):])
            progress.advance(batch_seconds=monotonic() - started)
        predictions = np.asarray(benchmark.LABELS)[np.mean(votes, axis=0).argmax(axis=1)]
        results[name] = {
            "swedia": benchmark.metrics(all_test, all_predicted),
            "klang": benchmark.metrics(benchmark.labels(external), predictions),
        }
    return results


def compare_sources(rixvox, counts):
    primary = read_json(benchmark.RUN / "report.json")
    strong = [read_snapshot(file) for file in sorted((benchmark.RUN / "swedia").glob("*.bin"))]
    strong = [row for row in strong if "features" in row]
    klang = [read_snapshot(file) for file in sorted((benchmark.RUN / "klang").glob("*.bin"))]
    external = [row for row in klang if row["row"]["split"] == "test"]
    if (dict(Counter(benchmark.labels(strong))) != primary["swedia_clips"]
            or dict(Counter(benchmark.labels(external))) != primary["klang_test"]):
        raise ValueError("Testcachen avviker från den färdiga huvudrapporten.")
    all_rows = strong + klang + rixvox
    if len({row["audio_sha256"] for row in all_rows}) != len(all_rows):
        raise ValueError("Exakta ljudduplikat i försöksunderlaget.")
    pool = defaultdict(list)
    for row in klang:
        if row["row"]["split"] == "train":
            pool[row["row"]["label"]].append(row)
    repetitions = 30
    rng = random.Random(42)
    scores = defaultdict(lambda: defaultdict(list))
    with TrainingProgress(2 * benchmark.FOLDS * (repetitions + 1),
                          description="Korsvalidering med RixVox och matchat Klang") as progress:
        results = evaluate(strong, external, rixvox, progress)
        for _ in range(repetitions):
            matched = [row for label, count in sorted(counts.items())
                       for row in rng.sample(pool[label], count)]
            for method, sources in evaluate(strong, external, matched, progress).items():
                for source, metrics in sources.items():
                    scores[method][source].append(metrics["balanced_accuracy"])
    percentiles = {method: {source: np.percentile(values, [10, 50, 90]).tolist()
                            for source, values in sources.items()} for method, sources in scores.items()}
    return {"rixvox_train": counts, "results": {name + "_plus_rixvox": metrics for name, metrics in results.items()},
            "matched_klang_balanced_accuracy_p10_p50_p90": percentiles}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default="cpu", choices=("cpu", "mps", "cuda"))
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    with run_lock(RUN):
        manifest = RUN / "manifest-private.json"
        catalogue = None
        if manifest.exists():
            plan = read_json(manifest)
        else:
            catalogue = audit_rixvox.source_catalogue()
            labels = birthplace_labels()
            shards = select_shards(labels)
            candidates = {person: label for people in shards.values() for person, label in people.items()}
            parts = rixvox_local.metadata(RUN, sorted(shards), catalogue, candidates, {},
                                          fingerprint([audit_rixvox.REVISION, sorted(shards), candidates]))
            plan = select_audio(parts, candidates)
            if not plan:
                raise ValueError("Tomt RixVox-urval.")
            write_json(manifest, plan)
        counts = dict(Counter(row["label"] for row in plan))
        print(f"Valda RixVox-talare: {counts}", flush=True)
        rows = benchmark.extract("rixvox-pilot/features", plan,
                                 lambda pending: fetch(catalogue or audit_rixvox.source_catalogue(), plan, pending),
                                 args.device)
        if not args.prepare_only:
            write_json(RUN / "report.json", compare_sources(rows, counts))


if __name__ == "__main__":
    main()
