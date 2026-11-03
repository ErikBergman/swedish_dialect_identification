#!/usr/bin/env python3
"""Kör den fasta SweDia-utvärderingen och logga aggregerade resultat."""

import argparse
from datetime import datetime
import hashlib
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score

import cross_validate as cv
from prepare_swedia import BASE, source_request
from self_test import load_cached_features, training_binding
import train
from training_state import (decode_snapshot, fingerprint, read_json, read_snapshot,
                            run_lock, save_checkpoint, write_json)

ROOT = train.ROOT
RUNS = ROOT / "runs"
SOURCE = RUNS / "swedia-four-towns-v1"
SUITE = RUNS / "nearby-evaluation-v1"
LOG = ROOT / "docs/nearby-evaluations.json"
METHOD = "mfcc_clip_mean_four_model_mean_area_proxy_v1"
MAX_AUDIO_BYTES = 5 * 1024**2


def load_suite():
    path = SUITE / "manifest-private.json"
    if path.exists():
        return read_json(path)
    inventory = read_json(RUNS / "nearby-clips-v1/candidate-clips-private.json")
    rows = []
    for item in inventory:
        if item["source"] != "SweDia":
            continue
        url = item["audio_url"]
        size = item["head"]["bytes"]
        if (not item["head"]["verified_header"] or not url.startswith(BASE)
                or not url.lower().endswith(".wav") or not 44 < size <= MAX_AUDIO_BYTES):
            raise ValueError("Oväntad SweDia-post i det fasta urvalet.")
        rows.append({"url": url, "bytes": size, "town": item["places"][0], "area": item["area"],
                     "scope": item["scope"], "page": item["page"], "rights_reference": item["rights_reference"]})
    if len(rows) != 60 or len({r["page"] for r in rows}) != 60 or len({r["town"] for r in rows}) != 15:
        raise ValueError("Förväntade 60 talarval från 15 orter.")
    rows.sort(key=lambda row: row["url"])
    write_json(path, rows)
    return rows


def prepare_suite(rows, training_cache):
    training_urls = {r["record"]["url"] for r in training_cache}
    training_hashes = {r["audio_sha256"] for r in training_cache}
    seen_hashes, samples = set(), []
    software = train.software_binding()
    for index, row in enumerate(rows, 1):
        url = row["url"]
        if url in training_urls or not url.startswith(BASE) or not url.lower().endswith(".wav"):
            raise ValueError("Otillåten källa eller överlapp med träningsmaterialet.")
        key = fingerprint(row)
        path = SUITE / "features" / (key + ".bin")
        binding = fingerprint({"row": row, "features": train.FEATURE_CONFIG, "software": software})
        if path.exists():
            sample = read_snapshot(path)
            if sample["binding"] != binding:
                raise ValueError("Testprovets featurebindning avviker.")
        else:
            audio, _ = source_request(url, MAX_AUDIO_BYTES)
            if len(audio) != row["bytes"]:
                raise ValueError(f"Talprov {index} har ändrat storlek sedan inventeringen.")
            sample = {"binding": binding, "sha256": hashlib.sha256(audio).hexdigest(),
                      "features": train.extract_features(audio)}
            del audio
        if sample["sha256"] in training_hashes or sample["sha256"] in seen_hashes:
            raise ValueError(f"Ljuddubblett i testprov {index}.")
        seen_hashes.add(sample["sha256"])
        if not path.exists():
            save_checkpoint(path, sample)
        samples.append(sample)
        print(f"Testprover klara {index}/{len(rows)}", flush=True)
    return samples


def load_models(run, training_cache):
    if read_json(run / "report.json")["status"] != "complete":
        raise ValueError("Träningskörningen ska vara slutförd.")
    states, hashes = [], []
    for index, fold in enumerate(cv.make_folds(training_cache)):
        data = (run / f"fold-{index}/checkpoint.bin").read_bytes()
        state = decode_snapshot(data)
        if (state["epoch"] != state["config"]["epochs"] or state["offset"] != 0
                or state["binding"] != training_binding(fold, state["config"])):
            raise ValueError(f"Ofullständig eller obunden modell i testdel {index}.")
        if states and state["config"] != states[0]["config"]:
            raise ValueError("Modellerna har olika träningsinställningar.")
        states.append(state)
        hashes.append(hashlib.sha256(data).hexdigest())
    return states, hashes


def metrics(rows, predictions, classes):
    labels = [row["area"] for row in rows]
    correct = sum(a == b for a, b in zip(labels, predictions, strict=True))
    return {"clips": len(rows), "correct": correct, "accuracy": correct / len(rows),
            "macro_f1": f1_score(labels, predictions, labels=classes, average="macro", zero_division=0),
            "confusion_matrix": confusion_matrix(labels, predictions, labels=classes).tolist()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--run", type=Path, default=RUNS / "swedia-long-300-v1")
    group.add_argument("--train-epochs", type=int, help="Kör ordinarie längre träning följd av utvärderingen")
    args = parser.parse_args()
    run = args.run.resolve()
    if args.train_epochs is not None:
        subprocess.run([sys.executable, "-u", str(ROOT / "scripts/train_long.py"),
                        "--epochs", str(args.train_epochs)], check=True)
        run = RUNS / f"swedia-long-{args.train_epochs}-v1"
    if run.parent != RUNS or not run.is_dir():
        parser.error("Ange en befintlig körkatalog direkt under runs/.")
    with run_lock(SOURCE), run_lock(run), run_lock(SUITE):
        training_cache = load_cached_features(SOURCE)
        states, model_hashes = load_models(run, training_cache)
        rows = load_suite()
        samples = prepare_suite(rows, training_cache)
        classes = sorted({row["area"] for row in rows})
        if any(state["model"].classes_.tolist() != classes for state in states):
            raise ValueError("Modellens klasser skiljer sig från testets områden.")
        predictions = []
        for sample in samples:
            features = sample["features"]
            scores = [state["model"].predict_proba(state["scaler"].transform(features)).mean(axis=0)
                      for state in states]
            predictions.append(classes[int(np.mean(scores, axis=0).argmax())])
        nearby = [i for i, row in enumerate(rows) if row["scope"] == "namngivet_närområde"]
        result = {"run": run.name, "epochs": states[0]["epoch"], "model_sha256": model_hashes,
                  "suite": "swedia-nearby-v1", "suite_sha256": fingerprint([
                      {"row": row, "sha256": sample["sha256"]} for row, sample in zip(rows, samples, strict=True)]),
                  "method": METHOD, "class_order": classes, "towns": len({r["town"] for r in rows}),
                  "all": metrics(rows, predictions, classes),
                  "nearby": metrics([rows[i] for i in nearby], [predictions[i] for i in nearby], classes)}
        log = read_json(LOG) if LOG.exists() else []
        if not any(all(entry.get(k) == result[k] for k in ("model_sha256", "suite_sha256", "method")) for entry in log):
            result["evaluated_at"] = datetime.now(ZoneInfo("Europe/Stockholm")).isoformat()
            write_json(LOG, log + [result])
        print(f"Hela urvalet {result['all']['correct']}/{len(rows)}. Närområdet {result['nearby']['correct']}/{len(nearby)}.")
        print(LOG)


if __name__ == "__main__":
    main()
