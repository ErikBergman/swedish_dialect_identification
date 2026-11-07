#!/usr/bin/env python3
"""Fyra gruppseparerade testdelar med fast jämförelse efter 35 och 60 epoker."""

import argparse
import copy
from datetime import datetime
import hashlib
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

import numpy as np
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

import self_test
import train
from training_progress import TrainingProgress, training_source_digest
from training_state import (check_space, fingerprint, load_checkpoint, read_json,
                            read_snapshot, run_lock, save_checkpoint, write_json)

ROOT = Path(__file__).resolve().parents[1]
PLAN = {"version": "four-fold-v1", "epochs": [35, 60], "folds": 4,
        "test_fold": "i", "validation_fold": "(i+1)%4",
        "assignment": "original_test=0_validation=1_train_sorted_ids=2,3",
        "policy": "exploratory_cv_on_previously_used_people_no_model_selection"}


def make_folds(cache):
    train.validate_manifest({"records": [item["record"] for item in cache]})
    labels = sorted({item["record"]["label"] for item in cache})
    assigned, groups, recordings = {}, set(), set()
    for label in labels:
        items = [item for item in cache if item["record"]["label"] == label]
        by_split = {split: sorted((i for i in items if i["record"]["split"] == split),
                                 key=lambda i: i["record"]["id"])
                    for split in ("train", "validation", "test")}
        if [len(by_split[s]) for s in ("train", "validation", "test")] != [2, 1, 1]:
            raise ValueError("Korsvalideringen kräver exakt fyra grupper per klass, ursprungligen 2/1/1.")
        order = by_split["test"] + by_split["validation"] + by_split["train"]
        for index, item in enumerate(order):
            record = item["record"]
            if record["speaker_group"] in groups or record["recording_group"] in recordings:
                raise ValueError("Denna pilot kräver ett originalklipp per unik talar-/inspelningsgrupp.")
            groups.add(record["speaker_group"])
            recordings.add(record["recording_group"])
            assigned[record["id"]] = index
    folds = []
    for fold in range(4):
        rotated = []
        for item in cache:
            row = dict(item)
            row["record"] = dict(item["record"])
            number = assigned[row["record"]["id"]]
            split = "test" if number == fold else "validation" if number == (fold + 1) % 4 else "train"
            row["record"]["split"] = split
            # MFCC-värdena är oförändrade; ny split och ursprung binds till en separat körning.
            row["binding"] = fingerprint({"source_feature_binding": item["binding"],
                                          "fold": fold, "split": split, "plan": PLAN})
            rotated.append(row)
        train.validate_manifest({"records": [item["record"] for item in rotated]})
        folds.append(rotated)
    return folds


def run_fold(cache, directory, config, *, baseline_epoch=35, max_new_batches=None, progress=None):
    checkpoint = directory / "checkpoint.bin"
    baseline = directory / (f"epoch-{baseline_epoch}.bin")

    def save_baseline(state):
        if state["epoch"] == baseline_epoch and state["offset"] == 0 and not baseline.exists():
            save_checkpoint(baseline, copy.deepcopy(state))

    if checkpoint.exists() or checkpoint.with_name(checkpoint.name + ".previous").exists():
        current = load_checkpoint(checkpoint)
        if current["binding"] != self_test.training_binding(cache, config):
            raise ValueError("Foldens data eller inställningar har ändrats.")
        # Återställ snapshot även om processen dog precis efter batchens commit.
        save_baseline(current)
        if current["epoch"] >= baseline_epoch and not baseline.exists():
            raise ValueError("Baselinesnapshot saknas trots att träningen gått förbi den.")
    state, arrays = train.train_batches(cache, directory, config=config,
                                        after_commit=save_baseline, max_new_batches=max_new_batches,
                                        progress=progress)
    if state["epoch"] < config["epochs"]:
        return None
    before = read_snapshot(baseline)
    if before["epoch"] != baseline_epoch or before["binding"] != state["binding"]:
        raise ValueError("Baselinesnapshot har fel epoch eller bindning.")
    result = {}
    # StandardScaler summerar i float64. Kontrollreferensen ska använda samma
    # precision; ett float32-medel kan annars ge ett falskt läckagelarm.
    diagnostic_arrays = {**arrays, "train": (arrays["train"][0].astype(np.float64), arrays["train"][1])}
    for point in (before, state):
        report, predictions = self_test.diagnose(point, diagnostic_arrays, cache)
        report["status"] = "diagnostic_snapshot" if point["epoch"] < config["epochs"] else "complete"
        report["completed_epochs"] = point["epoch"]
        report["evaluation_policy"] = PLAN["policy"]
        result[str(point["epoch"])] = {"report": report, "test_predictions": predictions["test"]}
    write_json(directory / "evaluation-private.json", result)
    return result


def aggregate(results, classes):
    if len(results) != PLAN["folds"]:
        raise ValueError("Samtliga fyra foldar måste ingå i jämförelsen.")
    paired = [[(row["record_id"], row["true"]) for result in results
               for row in result[str(epoch)]["test_predictions"]] for epoch in PLAN["epochs"]]
    if paired[0] != paired[1]:
        raise ValueError("Epochpunkterna har olika testgrupper eller etiketter.")
    pooled = {}
    for epoch in PLAN["epochs"]:
        rows, fold_scores, baselines = [], [], []
        for result in results:
            point = result[str(epoch)]
            rows.extend(point["test_predictions"])
            metrics = point["report"]["splits"]["test"]
            fold_scores.append(metrics["speaker_accuracy"])
            baselines.append(metrics["majority_speaker_accuracy"])
        if len({row["record_id"] for row in rows}) != len(rows):
            raise ValueError("Samma grupp testades mer än en gång i den poolade jämförelsen.")
        true, predicted = [r["true"] for r in rows], [r["predicted"] for r in rows]
        pooled[str(epoch)] = {"test_groups": len(rows), "speaker_accuracy": accuracy_score(true, predicted),
            "speaker_macro_f1": f1_score(true, predicted, labels=classes, average="macro", zero_division=0),
            "class_order": classes, "speaker_confusion_matrix": confusion_matrix(true, predicted, labels=classes).tolist(),
            "fold_accuracy": fold_scores, "majority_speaker_accuracy": float(np.mean(baselines))}
    return pooled


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "runs/swedia-four-towns-v1")
    parser.add_argument("--reference", type=Path, default=ROOT / "runs/swedia-self-test-v1")
    parser.add_argument("--output", type=Path, default=ROOT / "runs/swedia-cross-validation-v2")
    args = parser.parse_args()
    source, reference, output = (p.resolve() for p in (args.source, args.reference, args.output))
    paths = (source, reference, output)
    if any(not p.is_relative_to(ROOT / "runs") or p == ROOT / "runs" for p in paths):
        parser.error("Körkatalogerna måste ligga under runs/.")
    if any(a.is_relative_to(b) or b.is_relative_to(a) for i, a in enumerate(paths) for b in paths[i+1:]):
        parser.error("Körkatalogerna ska vara separata.")
    for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, train.stop_handler)
    try:
        with run_lock(source), run_lock(reference), run_lock(output):
            check_space(output)
            started = time.monotonic()
            protected = [p for directory in (source, reference) for p in directory.rglob("*")
                         if p.is_file() and p.name != "run.lock"]
            originals = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in protected}
            cache = self_test.load_cached_features(source)
            reference_state = read_snapshot(reference / "checkpoint.bin")
            if (reference_state["epoch"] != 35 or reference_state["offset"] != 0 or
                    reference_state["config"]["epochs"] != 35 or
                    reference_state["binding"] != self_test.training_binding(cache, reference_state["config"])):
                raise ValueError("Den tidigare 35-epoksmodellens bindning eller position avviker.")
            config = {**reference_state["config"], "epochs": PLAN["epochs"][-1]}
            provenance = {"plan": PLAN, "config": config, "software": train.software_binding(),
                          "runner_sha256": training_source_digest(Path(__file__)),
                          "input_sha256": originals}
            journal = output / "plan-private.json"
            if journal.exists() and read_json(journal) != provenance:
                raise ValueError("Plan eller källartefakter har ändrats; välj en ny körkatalog.")
            write_json(journal, provenance)
            folds = make_folds(cache)
            write_json(output / "splits-private.json", {
                str(n): [item["record"] for item in fold] for n, fold in enumerate(folds)})
            results = []
            with TrainingProgress(sum(train.batch_count(fold, config) for fold in folds)) as progress:
                for number, fold in enumerate(folds):
                    result = run_fold(fold, output / f"fold-{number}", config, progress=progress)
                    results.append(result)
                    if number == 0:
                        # Fold 0 har exakt originalets split: prefixet ska återge den faktiska 35-epoksmodellen.
                        prefix = read_snapshot(output / "fold-0/epoch-35.bin")
                        for key in ("coef_", "intercept_"):
                            np.testing.assert_array_equal(getattr(prefix["model"], key), getattr(reference_state["model"], key))
                        np.testing.assert_array_equal(prefix["scaler"].mean_, reference_state["scaler"].mean_)
                        if prefix["model"].t_ != reference_state["model"].t_:
                            raise ValueError("Optimerartillståndet matchar inte referensen.")
            pooled = aggregate(results, reference_state["model"].classes_.tolist())
            if pooled["35"]["test_groups"] != len(cache):
                raise ValueError("Alla källtalargrupper ska ha testats exakt en gång.")
            if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != digest for p, digest in originals.items()):
                raise ValueError("Källartefakter har ändrats under körningen.")
            old, new = pooled["35"], pooled["60"]
            row_before = [r for result in results for r in result["35"]["test_predictions"]]
            row_after = [r for result in results for r in result["60"]["test_predictions"]]
            improved = sum(a["predicted"] != a["true"] and b["predicted"] == b["true"] for a,b in zip(row_before,row_after))
            regressed = sum(a["predicted"] == a["true"] and b["predicted"] != b["true"] for a,b in zip(row_before,row_after))
            revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True, check=True).stdout.strip()
            report = {"status": "complete", "plan": PLAN, "results": pooled,
                      "paired_changes": {"improved": improved, "regressed": regressed},
                      "original_split": {str(e): results[0][str(e)]["report"]["splits"] for e in PLAN["epochs"]},
                      "source_unchanged": True, "fold_0_at_35_matches_existing_model": True,
                      "new_people_added": 0, "audio_downloaded_bytes": 0,
                      "elapsed_seconds": time.monotonic() - started,
                      "rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024),
                      "git_commit_at_launch": revision,
                      "checked_at": datetime.now(ZoneInfo("Europe/Stockholm")).isoformat(),
                      "limitations": ["same_previously_used_16_groups", "overlapping_training_sets_between_folds",
                                      "source_locality_not_verified_upbringing", "interviewer_not_diarized",
                                      "no_new_independent_final_test", "no_best_epoch_selection"]}
            write_json(output / "report.json", report)
            print(f"Poolat test: 35 epoker {old['speaker_accuracy']:.1%}, 60 epoker {new['speaker_accuracy']:.1%}; {new['test_groups']} grupper.")
            print(f"Rapport: {output / 'report.json'}")
    except train.StopRequested:
        print("Avbrutet. Samma kommando återupptar varje fold efter senast sparade batch.")
        raise SystemExit(130)


if __name__ == "__main__":
    main()
