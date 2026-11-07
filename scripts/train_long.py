#!/usr/bin/env python3
"""Längre, återupptagbar fyrdelad träning på redan godkända lokala features."""

import argparse
from datetime import datetime
from pathlib import Path
import signal
import subprocess
from zoneinfo import ZoneInfo

from sklearn.metrics import accuracy_score, confusion_matrix, f1_score

import cross_validate as cv
import self_test
import train
from training_progress import TrainingProgress, training_source_digest
from training_state import check_space, read_json, run_lock, write_json

ROOT = Path(__file__).resolve().parents[1]


def summarize(results, epochs, classes):
    if len(results) != 4:
        raise ValueError("Alla fyra foldar måste vara färdiga.")
    report, identities = {}, None
    for epoch in (35, epochs):
        rows = [r for fold in results for r in fold[str(epoch)]["test_predictions"]]
        keys = [(r["record_id"], r["true"]) for r in rows]
        if len({key[0] for key in keys}) != len(keys) or identities is not None and identities != keys:
            raise ValueError("Testgrupper är dubblerade eller skiljer sig mellan epochpunkterna.")
        identities = keys
        true, predicted = [r["true"] for r in rows], [r["predicted"] for r in rows]
        report[str(epoch)] = {"test_groups": len(rows), "speaker_accuracy": accuracy_score(true, predicted),
            "speaker_macro_f1": f1_score(true, predicted, labels=classes, average="macro", zero_division=0),
            "class_order": classes, "speaker_confusion_matrix": confusion_matrix(true, predicted, labels=classes).tolist(),
            "fold_accuracy": [r[str(epoch)]["report"]["splits"]["test"]["speaker_accuracy"] for r in results]}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--epochs", type=int, default=300, help="Totalt antal epoker per fold, 36–10000")
    parser.add_argument("--check-only", action="store_true", help="Kontrollera lokala features utan att träna")
    args = parser.parse_args()
    if not 36 <= args.epochs <= 10000:
        parser.error("--epochs måste vara mellan 36 och 10000.")
    source = ROOT / "runs/swedia-four-towns-v1"
    output = ROOT / "runs" / f"swedia-long-{args.epochs}-v1"
    for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, train.stop_handler)
    try:
        with run_lock(source), run_lock(output):
            check_space(output)
            cache = self_test.load_cached_features(source)
            folds = cv.make_folds(cache)
            config = {**train.TRAIN_CONFIG, "epochs": args.epochs}
            plan = {"epochs": [35, args.epochs], "fold_assignment": cv.PLAN,
                    "training": config, "software": train.software_binding(),
                    "source_features": [r["binding"] for r in cache],
                    "script_sha256": {name: training_source_digest(Path(__file__).parent / name)
                                      for name in ("train_long.py", "cross_validate.py", "self_test.py")},
                    "policy": "fixed_epochs_exploratory_cv_no_model_selection"}
            path = output / "plan-private.json"
            if path.exists() and read_json(path) != plan:
                raise ValueError("Plan, kod eller källdata har ändrats; befintlig körning avvisas.")
            if args.check_only:
                print(f"Kontroll OK: {len(cache)} grupper, 4 foldar, lokala features. Ingen träning körd.")
                return
            write_json(path, plan)
            results = []
            with TrainingProgress(sum(train.batch_count(fold, config) for fold in folds)) as progress:
                for number, fold in enumerate(folds):
                    results.append(cv.run_fold(fold, output / f"fold-{number}", config, progress=progress))
            classes = sorted({r["record"]["label"] for r in cache})
            report = {"status": "complete", "plan": plan, "results": summarize(results, args.epochs, classes),
                      "new_people_added": 0, "audio_downloaded_bytes": 0,
                      "checked_at": datetime.now(ZoneInfo("Europe/Stockholm")).isoformat(),
                      "git_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                                                    text=True, check=True).stdout.strip(),
                      "limitations": ["same_previously_used_16_groups", "overlapping_training_sets_between_folds",
                                      "source_locality_not_verified_upbringing", "interviewer_not_diarized",
                                      "no_new_independent_final_test", "no_best_epoch_selection"]}
            if report["results"][str(args.epochs)]["test_groups"] != len(cache):
                raise ValueError("Antalet testgrupper matchar inte underlaget.")
            write_json(output / "report.json", report)
            print(f"Klar. Rapport: {output / 'report.json'}")
    except train.StopRequested:
        print("Avbrutet. Kör samma kommando igen; högst pågående batch behöver göras om.")
        raise SystemExit(130)


if __name__ == "__main__":
    main()
