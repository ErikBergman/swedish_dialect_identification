#!/usr/bin/env python3
"""Strömma Klang och träna en återupptagbar modell för latitud och longitud."""

import argparse
from collections import defaultdict
from contextlib import closing
import csv
import hashlib
from importlib.metadata import PackageNotFoundError, version
import io
from pathlib import Path
import shutil
import signal
import subprocess
from time import monotonic

import numpy as np
from sklearn.linear_model import SGDRegressor
from sklearn.preprocessing import StandardScaler

import build_geography as geography
from klang_stream import BLOCK_BYTES, REVISION, ROWS, SHARDS, RemoteParquet, decode_flac
import train
from training_progress import TrainingProgress, training_source_digest
from training_state import (CorruptCheckpoint, check_space, fingerprint, load_checkpoint, read_json,
                            read_snapshot, run_lock, save_checkpoint, write_json)


ROOT = train.ROOT
RUN = ROOT / "runs/klang-coordinates-v1"
EPOCHS = 30
BATCH = 8
SEED = 42
LICENSE = "https://creativecommons.org/licenses/by/4.0/"


def geography_targets():
    manifest = read_json(geography.DIRECTORY / "manifest.json")
    content = (geography.DIRECTORY / "locations.csv").read_bytes()
    if (manifest["targets"] != ["latitude", "longitude"] or manifest["coordinate_system"] != "EPSG:4326"
            or manifest["csv_sha256"] != hashlib.sha256(content).hexdigest()):
        raise ValueError("Koordinatdatasetet behöver byggas om med scripts/build_geography.py.")
    rows = csv.DictReader(io.StringIO(content.decode("utf-8"), newline=""))
    targets = {r["key"]: [float(r["latitude"]), float(r["longitude"])]
               for r in rows if r["kind"] == "postal_prefix"}
    return targets, manifest["csv_sha256"]


def parquet(stream):
    import pyarrow.parquet as pq

    return pq.ParquetFile(stream, buffer_size=BLOCK_BYTES, pre_buffer=False)


def source_index():
    groups = []
    with TrainingProgress(len(SHARDS), description="Klang-metadata") as progress:
        for shard in range(len(SHARDS)):
            started = monotonic()
            with RemoteParquet(shard) as stream, parquet(stream) as source:
                for number in range(source.num_row_groups):
                    table = source.read_row_group(number, columns=["id", "speaker", "region"], use_threads=False)
                    groups.append({"shard": shard, "group": number, "rows": table.to_pylist()})
            progress.advance(batch_seconds=monotonic() - started)
    rows = [r for group in groups for r in group["rows"]]
    if len(rows) != ROWS or len({r["id"] for r in rows}) != ROWS or any(not r["id"] or not r["speaker"] for r in rows):
        raise ValueError("Klang-indexet har fel antal klipp eller saknade talar-ID:n.")
    return groups


def eligible_groups(groups, targets):
    regions = defaultdict(set)
    for group in groups:
        for row in group["rows"]:
            if row["region"]:
                regions[row["speaker"]].add(row["region"])
    for group in groups:
        eligible = {offset: row for offset, row in enumerate(group["rows"])
                    if row["region"] in targets and len(regions[row["speaker"]]) == 1}
        if eligible:
            yield group, eligible


def read_audio(group, eligible, ffmpeg):
    with RemoteParquet(group["shard"]) as stream, parquet(stream) as source:
        offset = 0
        for batch in source.iter_batches(batch_size=BATCH, row_groups=[group["group"]],
                                         columns=["id", "audio"], use_threads=False):
            for item in batch.to_pylist():
                if offset in eligible:
                    row = eligible[offset]
                    if item["id"] != row["id"]:
                        raise ValueError("Ljudraden stämmer inte med Klang-indexet.")
                    yield offset, decode_flac(item["audio"]["bytes"], ffmpeg)
                offset += 1
            if offset > max(eligible):
                return
        if offset <= max(eligible):
            raise ValueError("Radgruppen tog slut före de förväntade ljudraderna.")


def feature_path(directory, row):
    return directory / "features" / (fingerprint(row["id"]) + ".bin")


def load_cached_features(directory, rows, binding):
    cached = {}
    for row in rows:
        try:
            sample = read_snapshot(feature_path(directory, row))
        except (CorruptCheckpoint, FileNotFoundError):
            continue
        if sample["binding"] != binding or sample["row"] != row:
            raise ValueError("Cachade Klang-features avviker från körplanen.")
        cached[row["id"]] = sample
    return cached


def read_features(group, eligible, ffmpeg):
    with closing(read_audio(group, eligible, ffmpeg)) as stream:
        for offset, audio in stream:
            yield offset, {"row": eligible[offset], "audio_sha256": hashlib.sha256(audio).hexdigest(),
                           "features": train.extract_features(audio).mean(axis=0)}


def prepare_features(directory, groups, binding, ffmpeg):
    rows = [row for _, eligible in groups for row in eligible.values()]
    cached = load_cached_features(directory, rows, binding)
    with TrainingProgress(len(rows), description="Ljudfeatures", saved=len(cached)) as progress:
        for group, eligible in groups:
            pending = {offset: row for offset, row in eligible.items() if row["id"] not in cached}
            if pending:
                started = monotonic()
                with closing(read_features(group, pending, ffmpeg)) as stream:
                    for offset, sample in stream:
                        clip_id = pending[offset]["id"]
                        sample["binding"] = binding
                        save_checkpoint(feature_path(directory, sample["row"]), sample)
                        cached[clip_id] = sample
                        progress.advance(batch_seconds=monotonic() - started)
                        started = monotonic()
    return [cached[row["id"]] for row in rows]


def split_samples(samples):
    by_audio = defaultdict(list)
    for sample in samples:
        by_audio[sample["audio_sha256"]].append(sample)
    shared = set()
    for matches in by_audio.values():
        speakers = {sample["row"]["speaker"] for sample in matches}
        if len(speakers) > 1:
            shared.update(speakers)
    unique = [matches[0] for matches in by_audio.values() if matches[0]["row"]["speaker"] not in shared]
    speakers = sorted({sample["row"]["speaker"] for sample in unique}, key=lambda key: fingerprint([SEED, key]))
    if len(speakers) < 5:
        raise ValueError("För få oberoende talar-ID:n för gruppdelning.")
    held_out = set(speakers[:len(speakers) // 5])
    train_set = [sample for sample in unique if sample["row"]["speaker"] not in held_out]
    test_set = [sample for sample in unique if sample["row"]["speaker"] in held_out]
    return train_set, test_set


def arrays(samples, targets):
    return np.stack([s["features"] for s in samples]), np.asarray([targets[s["row"]["region"]] for s in samples])


def fit(directory, binding, features, labels, *, variants=None):
    path = directory / "checkpoint.bin"
    if path.exists() or path.with_name(path.name + ".previous").exists():
        state = load_checkpoint(path)
        if state["binding"] != binding:
            raise ValueError("Klangs träningsunderlag eller körplan har ändrats.")
    else:
        state = {"binding": binding, "step": 0, "feature_scaler": StandardScaler().fit(features),
                 "target_scaler": StandardScaler().fit(labels),
                 "models": [SGDRegressor(learning_rate="constant", eta0=0.002, average=True,
                                         random_state=SEED, shuffle=False) for _ in range(2)]}
    x = state["feature_scaler"].transform(features)
    y = state["target_scaler"].transform(labels)
    if variants is not None:
        clip_indices = np.arange(len(x))
        variant_count = variants.shape[1]
        variants = state["feature_scaler"].transform(variants.reshape(-1, x.shape[1])).reshape(variants.shape)
        initial_slots = np.random.default_rng(SEED).integers(2 * variant_count, size=len(x))
    per_epoch = (len(x) + BATCH - 1) // BATCH
    with TrainingProgress(EPOCHS * per_epoch) as progress:
        progress.advance(saved=state["step"])
        for epoch in range(state["step"] // per_epoch, EPOCHS):
            epoch_features = x
            if variants is not None:
                slots = (initial_slots + epoch) % (2 * variant_count)
                epoch_features = np.where(slots[:, None] % 2 == 0, x, variants[clip_indices, slots // 2])
            order = np.random.default_rng(SEED + epoch).permutation(len(x))
            for index in range(state["step"] % per_epoch, per_epoch):
                started = monotonic()
                batch = order[index * BATCH:(index + 1) * BATCH]
                for column, model in enumerate(state["models"]):
                    model.partial_fit(epoch_features[batch], y[batch, column])
                state["step"] += 1
                save_checkpoint(path, state)
                progress.advance(batch_seconds=monotonic() - started)
    return state


def predict_coordinates(state, features):
    x = state["feature_scaler"].transform(features)
    coordinates = state["target_scaler"].inverse_transform(
        np.column_stack([model.predict(x) for model in state["models"]]))
    return np.clip(coordinates, [-90, -180], [90, 180])


def evaluate(state, features, labels):
    coordinates = predict_coordinates(state, features)
    errors = [geography.distance_km(predicted, expected)
              for predicted, expected in zip(coordinates, labels, strict=True)]
    baseline = [geography.distance_km(state["target_scaler"].mean_, expected) for expected in labels]
    return {"median_error_km": float(np.median(errors)), "mean_error_km": float(np.mean(errors)),
            "p90_error_km": float(np.percentile(errors, 90)), "baseline_mean_error_km": float(np.mean(baseline))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true", help="Kontrollera metadata och ett ljudprov utan träning")
    args = parser.parse_args()
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        parser.error("ffmpeg saknas på PATH.")
    try:
        arrow_version = version("pyarrow")
    except PackageNotFoundError:
        parser.error("Installera Apache Arrow från requirements-klang.lock i projektets .venv.")
    for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, train.stop_handler)
    try:
        with run_lock(RUN):
            check_space(RUN)
            targets, geography_sha256 = geography_targets()
            plan = {"revision": REVISION, "geography_sha256": geography_sha256, "epochs": EPOCHS,
                    "batch": BATCH, "seed": SEED, "software": train.software_binding(),
                    "pyarrow": arrow_version,
                    "ffmpeg": subprocess.check_output([ffmpeg, "-version"], text=True).splitlines()[0],
                    "scripts": {name: training_source_digest(Path(__file__).parent / name)
                                for name in ("train_klang.py", "klang_stream.py")},
                    "attribution": "Klang Research Team, Klang Dialects (https://huggingface.co/datasets/KlangAI/klang-dialects), CC BY 4.0, MFCC-bearbetning",
                    "geography_attribution": geography.ATTRIBUTION, "license": LICENSE}
            index_path = RUN / "index-private.json"
            if index_path.is_file():
                index = read_json(index_path)
                if index["plan"] != plan:
                    raise ValueError("Klangs låsta körplan har ändrats. Använd en ny körkatalog.")
            else:
                print("Läser Klang-metadata från den låsta Hugging Face-revisionen …", flush=True)
                index = {"plan": plan, "groups": source_index()}
                if not args.check_only:
                    write_json(index_path, index)
            groups = list(eligible_groups(index["groups"], targets))
            eligible_count = sum(len(rows) for _, rows in groups)
            print(f"{eligible_count}/{ROWS} klipp har en användbar prefixpunkt och konsekvent talarmetadata.", flush=True)
            if not groups:
                raise ValueError("Inga Klang-klipp kan mappas till en prefixpunkt.")
            if args.check_only:
                group, rows = groups[0]
                offset = next(iter(rows))
                with closing(read_features(group, {offset: rows[offset]}, ffmpeg)) as stream:
                    next(stream)
                print("Klang-strömmen och MFCC-extraktionen fungerar. Ingen träning körd.")
                return
            binding = fingerprint(index)
            samples = prepare_features(RUN, groups, binding, ffmpeg)
            train_set, test_set = split_samples(samples)
            binding = fingerprint({"index": binding, "audio": [s["audio_sha256"] for s in train_set]})
            state = fit(RUN, binding, *arrays(train_set, targets))
            results = {"status": "complete", "plan": plan, "checkpoint_binding": binding,
                       "source_clips": ROWS, "eligible_clips": eligible_count,
                       "removed_during_deduplication": len(samples) - len(train_set) - len(test_set),
                       "splits": {key: {"clips": len(part), "speaker_ids": len({s["row"]["speaker"] for s in part})}
                                  for key, part in (("train", train_set), ("test", test_set))},
                       "label_type": "self_reported_postal_prefix_proxy",
                       "limitations": ["postcode_prefix_is_not_upbringing", "speaker_ids_may_overlap_people"],
                       "test": evaluate(state, *arrays(test_set, targets))}
            write_json(RUN / "report.json", results)
            print(f"Träningen är klar. Modell: {RUN / 'checkpoint.bin'}")
            print(f"Resultat: {RUN / 'report.json'}")
    except train.StopRequested:
        print("Avbrutet. Kör samma kommando igen för att återuppta.")
        raise SystemExit(130)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
