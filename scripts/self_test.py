#!/usr/bin/env python3
"""Fortsätt en kopia högst fem epoker och granska befintligt test diagnostiskt."""

import argparse
import copy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

import numpy as np

import train
from training_state import (check_space, fingerprint, read_json, read_snapshot,
                            run_lock, save_checkpoint, write_json)

ROOT = Path(__file__).resolve().parents[1]
POLICY = "fixed_budget_existing_reviewed_test_diagnostic_only_no_model_selection"


def training_binding(cache, config):
    return fingerprint({"features": [item["binding"] for item in cache],
                        "training": config, "software": train.software_binding()})


def load_cached_features(source):
    manifest = read_json(source / "manifest.json")
    train.validate_manifest(manifest)
    for record in manifest["records"]:
        for path in (source / "features" / (record["id"] + ".bin"),
                     source / "objects" / (record["id"] + ".json")):
            if not path.is_file():
                raise ValueError("Alla features och objektmetadata måste redan finnas lokalt.")

    def object_provider(record, directory):
        return read_json(directory / "objects" / (record["id"] + ".json"))

    def reader(*args, **kwargs):
        raise ValueError("Nät och ny ljudbearbetning är avstängda i självtestet.")

    return train.prepare_features(manifest, source, object_provider=object_provider, reader=reader)


def continue_copy(cache, source_checkpoint, output, additional_epochs, *, max_new_batches=None):
    if not 1 <= additional_epochs <= 5:
        raise ValueError("Välj en kort körning om 1–5 extra epoker.")
    source = read_snapshot(source_checkpoint)
    if source["binding"] != training_binding(cache, source["config"]):
        raise ValueError("Källmodellens data-, kod- eller konfigurationsbindning avviker.")
    if source["epoch"] != source["config"]["epochs"] or source["offset"] != 0:
        raise ValueError("Källträningen ska vara avslutad innan en separat fortsättning görs.")
    config = {**source["config"], "epochs": source["epoch"] + additional_epochs}
    provenance = {"source_checkpoint_sha256": hashlib.sha256(source_checkpoint.read_bytes()).hexdigest(),
                  "source_binding": source["binding"], "source_epoch": source["epoch"],
                  "source_step": source["step"], "additional_epochs": additional_epochs,
                  "target_config": config, "target_binding": training_binding(cache, config),
                  "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  "evaluation_policy": POLICY}
    journal = output / "continuation.json"
    checkpoint = output / "checkpoint.bin"
    if journal.exists():
        if read_json(journal) != provenance:
            raise ValueError("Källmodell eller körplan har ändrats; använd en ny körkatalog.")
    else:
        if checkpoint.exists() or checkpoint.with_name(checkpoint.name + ".previous").exists():
            raise ValueError("Fortsättningscheckpoint utan ursprungsjournal avvisas.")
        write_json(journal, provenance)
    if not checkpoint.exists() and not checkpoint.with_name(checkpoint.name + ".previous").exists():
        initial = copy.deepcopy(source)
        # Explicit ny körplan i en separat katalog; ordinarie återupptagningskontroll ändras inte.
        initial["config"], initial["binding"] = config, provenance["target_binding"]
        save_checkpoint(checkpoint, initial)
    return train.train_batches(cache, output, config=config, max_new_batches=max_new_batches)


def diagnose(state, arrays, cache):
    report = train.evaluate(state, arrays, cache)
    predictions = {}
    train_x = arrays["train"][0]
    np.testing.assert_allclose(state["scaler"].mean_, train_x.mean(axis=0), atol=1e-6)
    if int(state["scaler"].n_samples_seen_) != len(train_x):
        raise ValueError("Skalningen matchar inte enbart träningsmaterialet.")
    for split in ("train", "validation", "test"):
        rows = []
        classes = state["model"].classes_.tolist()
        matrix = np.zeros((len(classes), len(classes)), dtype=int)
        window_correct = window_count = 0
        for item in cache:
            record = item["record"]
            if record["split"] != split:
                continue
            x = state["scaler"].transform(item["features"])
            scores = state["model"].predict_proba(x)
            if not np.isfinite(scores).all():
                raise ValueError("Icke-finita klasspoäng.")
            np.testing.assert_allclose(scores.sum(axis=1), 1, atol=1e-6)
            predicted = classes[int(scores.mean(axis=0).argmax())]
            label = record["label"]
            matrix[classes.index(label), classes.index(predicted)] += 1
            window_correct += int(np.sum(state["model"].predict(x) == label))
            window_count += len(x)
            rows.append({"record_id": record["id"], "true": label, "predicted": predicted})
        accuracy = float(matrix.trace() / matrix.sum())
        denominators = matrix.sum(axis=0) + matrix.sum(axis=1)
        f1 = float(np.divide(2 * matrix.diagonal(), denominators,
                            out=np.zeros(len(classes)), where=denominators != 0).mean())
        metrics = {"speaker_accuracy": accuracy, "speaker_macro_f1": f1,
                   "speaker_groups": len(rows), "class_order": classes,
                   "speaker_confusion_matrix": matrix.tolist(),
                   "windows": window_count, "window_accuracy": window_correct / window_count}
        if split in report["splits"]:
            for key, value in metrics.items():
                if isinstance(value, float):
                    np.testing.assert_allclose(report["splits"][split][key], value, atol=1e-12)
                elif report["splits"][split][key] != value:
                    raise ValueError("Oberoende omräkning av mått avviker från rapporten.")
        else:
            report["splits"][split] = metrics
        predictions[split] = rows
    report["evaluation_policy"] = POLICY
    report["limitations"].append("test_already_reviewed_not_new_independent_evaluation")
    return report, predictions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "runs/swedia-four-towns-v1")
    parser.add_argument("--output", type=Path, default=ROOT / "runs/swedia-self-test-v1")
    parser.add_argument("--additional-epochs", type=int, default=5, choices=range(1, 6))
    args = parser.parse_args()
    source, output = args.source.resolve(), args.output.resolve()
    if not all(path.is_relative_to(ROOT / "runs") and path != ROOT / "runs" for path in (source, output)):
        parser.error("Båda körkatalogerna måste ligga under runs/.")
    if source.is_relative_to(output) or output.is_relative_to(source):
        parser.error("Källkatalog och utdata ska vara separata kataloger.")
    for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, train.stop_handler)
    try:
        with run_lock(source), run_lock(output):
            check_space(output)
            started = time.monotonic()
            checkpoint = source / "checkpoint.bin"
            originals = {path: hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in (checkpoint, source / "report.json")}
            cache = load_cached_features(source)
            source_state = read_snapshot(checkpoint)
            arrays = train.training_arrays(cache)
            before, _ = diagnose(source_state, arrays, cache)
            old_report = read_json(source / "report.json")
            if old_report["checkpoint_binding"] != source_state["binding"] or any(
                    old_report["splits"][split] != before["splits"][split] for split in ("validation", "test")):
                raise ValueError("Den ursprungliga rapporten kunde inte reproduceras.")
            state, arrays = continue_copy(cache, checkpoint, output, args.additional_epochs)
            after, predictions = diagnose(state, arrays, cache)
            if any(hashlib.sha256(path.read_bytes()).hexdigest() != digest for path, digest in originals.items()):
                raise ValueError("Källmodell eller källrapport har ändrats under körningen.")
            revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                                      capture_output=True, check=True).stdout.strip()
            comparison = {"before": before, "after": after,
                          "checked_at": datetime.now(ZoneInfo("Europe/Stockholm")).isoformat(),
                          "git_commit_at_launch": revision,
                          "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                          "arguments": sys.argv, "source_unchanged": True,
                          "source_report_reproduced": True, "metrics_independently_recomputed": True,
                          "new_batches": state["step"] - source_state["step"],
                          "elapsed_seconds": time.monotonic() - started,
                          "rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024),
                          "audio_downloaded_bytes": 0}
            write_json(output / "report.json", after)
            write_json(output / "predictions-private.json", predictions)
            write_json(output / "comparison.json", comparison)
            print(json.dumps({"epochs": state["epoch"], "new_batches": comparison["new_batches"],
                              "before_test": before["splits"]["test"]["speaker_accuracy"],
                              "after_test": after["splits"]["test"]["speaker_accuracy"],
                              "comparison": str(output / "comparison.json")}, ensure_ascii=False, indent=2))
    except train.StopRequested:
        print("Avbrutet. Samma kommando fortsätter kopian från senast sparade batch.")
        raise SystemExit(130)


if __name__ == "__main__":
    main()
