#!/usr/bin/env python3
"""Träna en fristående, återupptagbar födelseortsmodell från strömmat RixVox-ljud."""

import argparse
from collections import Counter
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import re
import signal
from time import monotonic

import numpy as np
from sklearn.linear_model import SGDRegressor
from sklearn.preprocessing import StandardScaler

import build_geography as geography
import rixvox_birthplace_data as data
import train
from training_progress import TrainingProgress
from training_state import (atomic_write, check_space, encode_snapshot, fingerprint, load_checkpoint,
                            read_json, read_snapshot, run_lock, save_checkpoint, write_json)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RUN = ROOT / "runs/rixvox-birthplace-v1"
SPLITS = ("train", "validation", "test")
FEATURES = 26
EXPORT_BATCH = 4096


def run_plan(args):
    return {"version": "rixvox-birthplace-v1", "rixvox_revision": data.REVISION,
            "swerik_revision": data.SWERIK_REVISION, "target": "birthplace_coordinates_wgs84",
            "model": "MFCC mean/std, two averaged SGD regressors", "features": train.FEATURE_CONFIG,
            "epochs": args.epochs, "batch_size": args.batch_size, "seed": args.seed,
            "bookmark_every": args.bookmark_every, "shards": args.shards,
            "software": train.software_binding(), "pyarrow": version("pyarrow"),
            "source_sha256": {name: data.sha256(ROOT / "scripts" / name) for name in (
                "train_rixvox_birthplace.py", "rixvox_birthplace_data.py", "audit_rixvox.py", "klang_stream.py",
                "build_geography.py")},
            "quality": {"duration_ms": [6000, 30000], "language_sv_min": 0.9, "wer_max": 0.5},
            "attribution": data.ATTRIBUTION}


def finish_array(pending, target):
    with pending.open("rb") as stream:
        os.fsync(stream.fileno())
    os.replace(pending, target)
    descriptor = os.open(target.parent, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def export_dataset(directory, connection, registry, binding):
    path = directory / "dataset.json"
    if path.exists():
        result = read_json(path)
        if result["binding"] != binding:
            raise ValueError("Det sparade träningsunderlaget hör till en annan körplan.")
        with TrainingProgress(3, description="Verifierar featurefiler") as progress:
            for entry in result["arrays"].values():
                started = monotonic()
                if data.sha256(directory / entry["file"]) != entry["sha256"]:
                    raise ValueError("En exporterad featurefil är skadad. Välj en ny körkatalog.")
                progress.advance(batch_seconds=monotonic() - started)
        return result
    print("Tar bort ljuddubbletter. Ljud som kopplats till flera personer utesluts helt.", flush=True)
    check_space(directory)
    with connection:
        connection.execute("CREATE INDEX IF NOT EXISTS clips_audio_hash ON clips(audio_hash)")
        connection.execute("DROP TABLE IF EXISTS samples")
        connection.execute("""CREATE TABLE samples AS
            SELECT c.* FROM clips c JOIN (
                SELECT MIN(id) AS id FROM clips GROUP BY audio_hash
                HAVING COUNT(DISTINCT person) = 1
            ) u ON c.id = u.id""")
        connection.execute("CREATE INDEX samples_split_id ON samples(split,id)")
    counts = dict(connection.execute("SELECT split,COUNT(*) FROM samples GROUP BY split"))
    if any(counts.get(split, 0) < 1 for split in SPLITS):
        raise ValueError("Varje split behöver klipp från separata talare. Välj fler RixVox-filer.")
    people = sorted(registry["people"])
    person_index = {person: index for index, person in enumerate(people)}
    arrays = {}
    with TrainingProgress(sum(counts.values()), description="Bygger featurefiler") as progress:
        for split in SPLITS:
            target = directory / f"{split}.npy"
            pending = target.with_suffix(".npy.pending")
            matrix = np.lib.format.open_memmap(pending, mode="w+", dtype="<f8", shape=(counts[split], FEATURES + 3))
            cursor = connection.execute(
                "SELECT person,latitude,longitude,features FROM samples WHERE split=? ORDER BY id", (split,))
            offset = 0
            while rows := cursor.fetchmany(EXPORT_BATCH):
                started = monotonic()
                check_space(directory)
                batch = np.empty((len(rows), FEATURES + 3), dtype="<f8")
                for index, (person, latitude, longitude, features) in enumerate(rows):
                    vector = np.frombuffer(features, dtype="<f4")
                    if vector.shape != (FEATURES,) or not np.isfinite(vector).all():
                        raise ValueError("Ogiltig cachad featurevektor.")
                    batch[index] = [*vector, latitude, longitude, person_index[person]]
                matrix[offset:offset + len(rows)] = batch
                offset += len(rows)
                progress.advance(batch_seconds=monotonic() - started, units=len(rows))
            matrix.flush()
            del matrix
            if offset != counts[split]:
                raise ValueError("Exporten gav fel antal featurevektorer.")
            finish_array(pending, target)
            arrays[split] = {"file": target.name, "rows": offset, "sha256": data.sha256(target)}
    result = {"binding": binding, "arrays": arrays, "people": people,
              "speakers_by_split": dict(connection.execute("SELECT split,COUNT(DISTINCT person) FROM samples GROUP BY split")),
              "before_deduplication": connection.execute("SELECT COUNT(*) FROM clips").fetchone()[0],
              "after_deduplication": sum(counts.values()),
              "rejected_signal": connection.execute("SELECT COALESCE(SUM(rejected),0) FROM groups").fetchone()[0]}
    write_json(path, result)
    return result


def fit_scalers(directory, matrix, binding):
    path = directory / "scalers.bin"
    if path.exists() or path.with_name(path.name + ".previous").exists():
        state = load_checkpoint(path)
        if state["binding"] != binding:
            raise ValueError("Skalningen hör till ett annat träningsunderlag.")
    else:
        state = {"binding": binding, "offset": 0, "x": StandardScaler(), "y": StandardScaler()}
    total = math.ceil(len(matrix) / EXPORT_BATCH)
    with TrainingProgress(total, description="Skalning", saved=math.ceil(state["offset"] / EXPORT_BATCH)) as progress:
        for offset in range(state["offset"], len(matrix), EXPORT_BATCH):
            started = monotonic()
            batch = matrix[offset:offset + EXPORT_BATCH]
            state["x"].partial_fit(batch[:, :FEATURES])
            state["y"].partial_fit(batch[:, FEATURES:FEATURES + 2])
            state["offset"] += len(batch)
            save_checkpoint(path, state)
            progress.advance(batch_seconds=monotonic() - started)
    return state


def bookmark(directory, name, state):
    atomic_write(directory / "bookmarks" / f"{name}.bin", encode_snapshot(state))


def fit(directory, matrix, scalers, binding, config, *, initial=None, max_new_batches=None):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "checkpoint.bin"
    existing = path.exists() or path.with_name(path.name + ".previous").exists()
    if existing:
        state = load_checkpoint(path)
    elif initial is not None:
        state = initial
    else:
        state = {"binding": binding, "step": 0, "feature_scaler": scalers["x"], "target_scaler": scalers["y"],
                 "models": [SGDRegressor(learning_rate="constant", eta0=0.002, average=True,
                                         shuffle=False, random_state=config["seed"]) for _ in range(2)]}
    per_epoch = math.ceil(len(matrix) / config["batch_size"])
    total = config["epochs"] * per_epoch
    if state["binding"] != binding or not 0 <= state["step"] <= total:
        raise ValueError("Checkpointen hör till andra data, beroenden eller träningsinställningar.")
    if not existing:
        save_checkpoint(path, state)
    # A stop between committing the latest batch and writing its bookmark is recoverable.
    if state["step"] and state["step"] % per_epoch == 0:
        bookmark(directory, f"epok-{state['step'] // per_epoch:03d}", state)
    if state["step"] and state["step"] % config["bookmark_every"] == 0:
        bookmark(directory, f"batch-{state['step']:09d}", state)
    print(f"Fortsätter efter {state['step']} sparade batcher. Bokmärken i {directory / 'bookmarks'}", flush=True)
    new_batches = 0
    with TrainingProgress(total, description="Träning totalt", saved=state["step"]) as progress:
        epoch_task = progress.progress.add_task(
            f"Epok {min(state['step'] // per_epoch + 1, config['epochs'])}/{config['epochs']}",
            total=per_epoch, completed=per_epoch if state["step"] == total else state["step"] % per_epoch, timing="")
        for epoch in range(state["step"] // per_epoch, config["epochs"]):
            # Reconstruct the exact order after interruption; models save the optimizer counters.
            order = np.random.default_rng(config["seed"] + epoch).permutation(len(matrix))
            progress.progress.update(epoch_task, description=f"Epok {epoch + 1}/{config['epochs']}")
            for index in range(state["step"] % per_epoch, per_epoch):
                started = monotonic()
                selection = order[index * config["batch_size"]:(index + 1) * config["batch_size"]]
                batch = matrix[selection]
                x = state["feature_scaler"].transform(batch[:, :FEATURES])
                y = state["target_scaler"].transform(batch[:, FEATURES:FEATURES + 2])
                for column, model in enumerate(state["models"]):
                    model.partial_fit(x, y[:, column])
                state["step"] += 1
                save_checkpoint(path, state)
                if state["step"] % config["bookmark_every"] == 0:
                    bookmark(directory, f"batch-{state['step']:09d}", state)
                if state["step"] % per_epoch == 0:
                    name = f"epok-{epoch + 1:03d}"
                    bookmark(directory, name, state)
                    progress.console.print(f"Bokmärke sparat · {name} · batch {state['step']}")
                progress.progress.update(epoch_task, completed=index + 1, timing=f"Sparat · batch {state['step']}")
                progress.advance(batch_seconds=monotonic() - started)
                new_batches += 1
                if max_new_batches is not None and new_batches >= max_new_batches:
                    return state
            if epoch + 1 < config["epochs"]:
                progress.progress.update(epoch_task, completed=0, timing="")
    return state


def evaluate(state, matrix, description):
    errors = np.empty(len(matrix))
    baseline = np.empty(len(matrix))
    people = np.asarray(matrix[:, -1], dtype=np.int64)
    with TrainingProgress(math.ceil(len(matrix) / EXPORT_BATCH), description=description) as progress:
        for offset in range(0, len(matrix), EXPORT_BATCH):
            started = monotonic()
            batch = matrix[offset:offset + EXPORT_BATCH]
            x = state["feature_scaler"].transform(batch[:, :FEATURES])
            predicted = state["target_scaler"].inverse_transform(np.column_stack([m.predict(x) for m in state["models"]]))
            predicted = np.clip(predicted, [-90, -180], [90, 180])
            expected = batch[:, FEATURES:FEATURES + 2]
            stop = offset + len(batch)
            errors[offset:stop] = [geography.distance_km(p, y) for p, y in zip(predicted, expected, strict=True)]
            baseline[offset:stop] = [geography.distance_km(state["target_scaler"].mean_, y) for y in expected]
            progress.advance(batch_seconds=monotonic() - started)
    counts = np.bincount(people)
    per_person = np.bincount(people, weights=errors)[counts > 0] / counts[counts > 0]
    return {"clips": len(matrix), "speakers": int(np.count_nonzero(counts)),
            "median_error_km": float(np.median(errors)), "mean_error_km": float(np.mean(errors)),
            "p90_error_km": float(np.percentile(errors, 90)), "equal_speaker_mean_error_km": float(per_person.mean()),
            "baseline_mean_error_km": float(baseline.mean())}


def show_status(directory):
    for name in ("plan.json", "dataset.json", "report.json"):
        path = directory / name
        if path.exists():
            value = read_json(path)
            if name == "dataset.json":
                value = {"arrays": value["arrays"], "speakers_by_split": value["speakers_by_split"]}
            print(name, json.dumps(value, ensure_ascii=False, indent=2))
    checkpoint = directory / "checkpoint.bin"
    if checkpoint.exists() or checkpoint.with_name(checkpoint.name + ".previous").exists():
        print("Sparade batcher", load_checkpoint(checkpoint)["step"])
    print("Bokmärken", ", ".join(p.stem for p in sorted((directory / "bookmarks").glob("*.bin"))) or "Inga ännu")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=256)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--bookmark-every", type=int, default=10000)
    parser.add_argument("--resume-from", help="Bokmärkesnamn, exempelvis epok-003. Återstarten får en egen underkatalog.")
    parser.add_argument("--shards", type=lambda text: sorted(set(map(int, text.split(',')))), default=list(range(944)),
                        help="Begränsat förkontrollsurval, exempelvis 551,777. Standard är alla 944 filer.")
    parser.add_argument("--check-only", action="store_true", help="Kontrollera import och högst en ny ljudgrupp; träna sedan med samma kommando utan flaggan.")
    parser.add_argument("--status", action="store_true", help="Visa lokalt sparat läge utan nätåtkomst.")
    args = parser.parse_args(argv)
    if (min(args.epochs, args.batch_size, args.bookmark_every) < 1 or args.seed < 0
            or not args.shards or not all(0 <= n < 944 for n in args.shards)):
        parser.error("Välj positiva träningsvärden och filnummer 0–943.")
    if args.resume_from and not re.fullmatch(r"(?:epok-[0-9]{3,}|batch-[0-9]{9,})", args.resume_from):
        parser.error("Ange ett bokmärkesnamn från körningens bookmarks-katalog.")
    directory = args.run_dir.expanduser().resolve()
    if args.status:
        show_status(directory)
        return
    for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, train.stop_handler)
    try:
        with run_lock(directory):
            plan = run_plan(args)
            plan_path = directory / "plan.json"
            if plan_path.exists() and read_json(plan_path) != plan:
                raise ValueError("Körplanen har ändrats. Behåll samma inställningar eller välj en ny --run-dir.")
            write_json(plan_path, plan)
            report_path = directory / "report.json"
            checkpoint_path = directory / "checkpoint.bin"
            if not args.resume_from and report_path.exists() and checkpoint_path.exists():
                previous = read_json(report_path)
                if (previous.get("status") == "complete" and previous.get("plan") == plan
                        and previous.get("checkpoint_sha256") == data.sha256(checkpoint_path)):
                    print(f"Körningen är redan klar. Resultat: {report_path}")
                    return
            registry = data.load_people(directory, args.seed)
            binding = fingerprint([plan, registry])
            catalogue, parts = data.metadata(directory, registry, binding, args.shards)
            exclusions = Counter()
            for part in parts.values():
                exclusions.update(part["excluded"])
            write_json(directory / "coverage.json", {
                "source_rows": sum(p["source_rows"] for p in parts.values()), "excluded": dict(exclusions),
                "eligible_clips": sum(len(g["rows"]) for p in parts.values() for g in p["groups"]),
                "coordinate_people": len(registry["people"]), "target": "birthplace"})
            binding = fingerprint([binding, {str(n): fingerprint(part) for n, part in parts.items()}])
            connection = data.feature_database(directory / "features.sqlite3", binding)
            try:
                data.prepare_features(directory, connection, catalogue, parts, registry, check_only=args.check_only)
                if args.check_only:
                    print("Förkontroll klar. Kör samma kommando utan --check-only för att fortsätta.")
                    return
                dataset = export_dataset(directory, connection, registry, binding)
            finally:
                connection.close()
            matrices = {split: np.load(directory / dataset["arrays"][split]["file"], mmap_mode="r", allow_pickle=False)
                        for split in SPLITS}
            fitted_binding = fingerprint([binding, dataset])
            scalers = fit_scalers(directory, matrices["train"], fitted_binding)
            output, initial = directory, None
            if args.resume_from:
                initial = read_snapshot(directory / "bookmarks" / f"{args.resume_from}.bin")
                output = directory / "restarts" / args.resume_from
            state = fit(output, matrices["train"], scalers, fitted_binding, plan, initial=initial)
            report = {"status": "complete", "plan": plan, "checkpoint_binding": fitted_binding,
                      "checkpoint_sha256": data.sha256(output / "checkpoint.bin"),
                      "data": {key: dataset[key] for key in ("speakers_by_split", "before_deduplication", "after_deduplication")},
                      "validation": evaluate(state, matrices["validation"], "Validering"),
                      "test": evaluate(state, matrices["test"], "Sluttest")}
            write_json(output / "report.json", report)
            print("Klart. Modell", output / "checkpoint.bin")
            print("Resultat", output / "report.json")
            print(f"Testets medianfel mot födelseort: {report['test']['median_error_km']:.1f} km")
    except train.StopRequested:
        parser.exit(130, "Avbrutet. Kör samma kommando igen för att återuppta senast sparade arbete.\n")
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        parser.exit(1, f"Födelseortsträning: {error}\nKör samma kommando igen efter att felet åtgärdats.\n")


if __name__ == "__main__":
    main()
