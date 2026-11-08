#!/usr/bin/env python3
"""Komplettera Klangs koordinatmodell med åtta granskade RixVox-talare."""

import argparse
from collections import Counter
import hashlib
from pathlib import Path
import shutil
import signal
import subprocess

import numpy as np

import rixvox_local as rix
import train_klang as klang
import train_klang_augmented as aug
from training_state import (check_space, decode_snapshot, fingerprint, read_json,
                            read_snapshot, run_lock, write_json)


RUN = klang.ROOT / "runs/rixvox-local-klang-v1"
REVIEW = klang.ROOT / "runs/rixvox-geography-review-v1"
EVIDENCE = klang.ROOT / "runs/rixvox-upbringing-v1"
ATTRIBUTION = ("Innehåller information från KBLab, RixVox-v2, "
               "https://huggingface.co/datasets/KBLab/rixvox-v2, ODC-BY, "
               "https://opendatacommons.org/licenses/by/1.0/. "
               "RixVox-v2 innehåller uppgifter från Sveriges riksdags öppna data.")


def load_control(train_set, test_set, original_hash):
    report = read_json(aug.RUN / "report.json")
    plan = report["plan"]
    binding = fingerprint(plan)
    content = (aug.RUN / "checkpoint.bin").read_bytes()
    state = decode_snapshot(content)
    expected = klang.EPOCHS * ((len(train_set) + klang.BATCH - 1) // klang.BATCH)
    if (report["status"] != "complete" or plan["baseline_checkpoint_sha256"] != original_hash
            or report["checkpoint_binding"] != binding or state["binding"] != binding or state["step"] != expected
            or fingerprint(plan["effects"]) != fingerprint(aug.EFFECTS)
            or plan["software"] != klang.train.software_binding()):
        raise ValueError("Den slutförda Klang-augmenteringen matchar inte körplanen.")
    variants = {}
    for split, samples in (("train", train_set), ("test", test_set)):
        features = []
        for sample in samples:
            record = read_snapshot(klang.feature_path(aug.RUN, sample["row"]))
            if (record["binding"] != binding or record["split"] != split
                    or record["audio_sha256"] != sample["audio_sha256"]
                    or record["features"].shape != (len(aug.EFFECTS), len(sample["features"]))
                    or not np.isfinite(record["features"]).all()):
                raise ValueError("Cachad Klang-augmentering avviker från körplanen.")
            features.append(record["features"])
        variants[split] = np.stack(features)
    return state, variants, hashlib.sha256(content).hexdigest(), report["splits"]


def unique_records(records, people, held_out_audio):
    by_hash = {}
    ambiguous = set()
    for record in records:
        digest = record["audio_sha256"]
        if record["features"] is None or digest in held_out_audio or record["source_sha256"] in held_out_audio:
            continue
        previous = by_hash.setdefault(digest, record)
        if previous["row"]["person"] != record["row"]["person"]:
            ambiguous.add(digest)
    usable = [record for digest, record in by_hash.items() if digest not in ambiguous]
    clips = Counter(record["row"]["person"] for record in usable)
    if set(clips) != set(people):
        raise ValueError(f"Efter ljudkontroll har {len(clips)}/{len(people)} talare klipp kvar. "
                         "Träningen kräver minst ett klipp per granskad talare.")
    return usable


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata-only", action="store_true",
                        help="Spara klippurvalet från metadata och avsluta före ljudströmning.")
    args = parser.parse_args()
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        parser.error("FFmpeg behövs på PATH.")
    for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, klang.train.stop_handler)
    try:
        with run_lock(RUN):
            check_space(RUN)
            ffmpeg_details = subprocess.check_output([ffmpeg, "-version"], text=True).splitlines()
            targets, geography_digest = klang.geography_targets()
            _, train_set, test_set, _, original_hash, _ = aug.load_baseline(targets, geography_digest, ffmpeg_details[0])
            baseline, variants, baseline_hash, splits = load_control(train_set, test_set, original_hash)
            people, dates, files = rix.input_plan(REVIEW, EVIDENCE, geography_digest)
            plan = {"revision": rix.REVISION, "attribution": ATTRIBUTION, "geography_sha256": geography_digest,
                    "baseline_checkpoint_sha256": baseline_hash, "software": klang.train.software_binding(),
                    "ffmpeg": ffmpeg_details, "epochs": klang.EPOCHS, "batch": klang.BATCH, "seed": klang.SEED,
                    "review_sha256": hashlib.sha256((REVIEW / "reviews-private.json").read_bytes()).hexdigest(),
                    "review_inputs_sha256": fingerprint([people, dates, files]),
                    "scripts": {Path(module.__file__).name: hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
                                for module in (rix, klang, aug)},
                    "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
            binding = fingerprint(plan)
            catalogue = rix.source_catalogue()
            parts = rix.metadata(RUN, files, catalogue, people, dates, binding)
            selected = rix.choose_clips(parts, people)
            clip_counts = Counter(row["person"] for row in selected)
            if set(clip_counts) != set(people):
                raise ValueError(f"Metadataurvalet har klipp för {len(clip_counts)}/{len(people)} talare.")
            write_json(RUN / "selection-private.json", {"binding": binding, "rows": selected})
            print(f"Urval: {len(selected)} RixVox-segment från {len(clip_counts)} talare i Bara- och Foleområdet.",
                  flush=True)
            if args.metadata_only:
                return
            records = rix.audio_features(RUN, selected, catalogue, binding, ffmpeg)
            held_out = {sample["audio_sha256"] for sample in test_set}
            # Check exact source-byte duplicates against the frozen external benchmark when its cache is available.
            for row in aug.nearby.load_suite() if (aug.nearby.SUITE / "manifest-private.json").is_file() else ():
                path = aug.nearby.SUITE / "features" / f"{fingerprint(row)}.bin"
                if path.exists():
                    held_out.add(read_snapshot(path)["sha256"])
            usable = unique_records(records, people, held_out)
            rix_x = np.stack([r["features"] for r in usable])
            rix_y = np.asarray([people[r["row"]["person"]]["reference_point_wgs84"] for r in usable])
            train_x, train_y = klang.arrays(train_set, targets)
            test_x, test_y = klang.arrays(test_set, targets)
            extra = np.repeat(rix_x[:, None, :], len(aug.EFFECTS), axis=1)
            fitted_binding = fingerprint([binding, [[r["row"], r["audio_sha256"]] for r in usable]])
            combined = klang.fit(RUN, fitted_binding, np.concatenate([train_x, rix_x]),
                                 np.concatenate([train_y, rix_y]), variants=np.concatenate([variants["train"], extra]))
            model_hash = hashlib.sha256((RUN / "checkpoint.bin").read_bytes()).hexdigest()
            areas = {}
            for area in ("Bara", "Fole"):
                area_rows = [r["row"] for r in usable if people[r["row"]["person"]]["area"] == area]
                areas[area] = {"speakers": len({r["person"] for r in area_rows}), "clips": len(area_rows),
                               "seconds": sum(r["duration_ms"] for r in area_rows) / 1000}
            report = {"status": "complete", "plan": plan, "checkpoint_binding": fitted_binding, "klang_splits": splits,
                      "rixvox": {"selected_clips": len(selected), "train_clips": len(usable), "areas": areas},
                      "test": {"klang_augmented": aug.compare(baseline, test_x, variants["test"], test_y),
                               "klang_plus_rixvox": aug.compare(combined, test_x, variants["test"], test_y)},
                      "swedia": aug.compare_swedia(baseline, combined, model_hash, run_name=RUN.name)}
            write_json(RUN / "report.json", report)
            print(f"Modell: {RUN / 'checkpoint.bin'}")
            print(f"Resultat: {RUN / 'report.json'}")
    except klang.train.StopRequested:
        parser.exit(130, "Avbrutet. Kör samma kommando igen för att återuppta.\n")
    except (ImportError, OSError, KeyError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"RixVox-träning: {error}\n")


if __name__ == "__main__":
    main()
