#!/usr/bin/env python3
"""Jämför Klang-träning med och utan dataaugmentering på samma talaruppdelning."""

import argparse
from contextlib import closing
from datetime import datetime
import hashlib
import io
from pathlib import Path
import shutil
import signal
import subprocess
from time import monotonic
import wave
from zoneinfo import ZoneInfo

import numpy as np
from scipy.signal import butter, sosfilt

import evaluate_nearby as nearby
from live_dialect import reference_points
import train_klang as klang
from training_progress import TrainingProgress, training_source_digest
from training_state import (CorruptCheckpoint, check_space, decode_snapshot, fingerprint, read_json,
                            read_snapshot, run_lock, save_checkpoint, write_json)


RUN = klang.ROOT / "runs/klang-augmented-v1"
RATE = klang.train.FEATURE_CONFIG["sample_rate"]
PCM = ["-f", "f32le", "-ar", str(RATE), "-ac", "1"]
# One effect at a time, with held-out intensities for the test clips.
EFFECTS = {
    "pitch_down": ("pitch", (-1.5,), (-2.0,)),
    "pitch_up": ("pitch", (1.5,), (2.0,)),
    "bandwidth": ("bandpass", (150, 4800), (300, 3400)),
    "noise": ("noise", (24,), (18,)),
    "opus": ("opus", (24,), (16,)),
    "echo": ("echo", (55, 0.14), (80, 0.22)),
}


def ffmpeg_pipe(executable, audio, source, output):
    return subprocess.run(
        [executable, "-nostdin", "-hide_banner", "-v", "error", *source, "-i", "pipe:0",
         *output, "pipe:1"], input=audio, capture_output=True, check=True, timeout=30,
    ).stdout


def rms(samples):
    return float(np.linalg.norm(samples.astype(np.float64)) / np.sqrt(len(samples)))


def modify(samples, effect, params, ffmpeg, rng, original_rms):
    if effect == "pitch":
        pitch = 2 ** (params[0] / 12)
        audio = ffmpeg_pipe(ffmpeg, samples.tobytes(), PCM, [
            "-af", f"rubberband=pitch={pitch:.12f}:formant=preserved:pitchq=quality", "-f", "f32le",
        ])
        variant = np.frombuffer(audio, dtype="<f4")
    elif effect == "opus":
        encoded = ffmpeg_pipe(ffmpeg, samples.tobytes(), PCM, [
            "-c:a", "libopus", "-b:a", f"{params[0]}k", "-vbr", "off", "-f", "ogg",
        ])
        audio = ffmpeg_pipe(ffmpeg, encoded, ["-f", "ogg"], ["-ar", str(RATE), "-ac", "1", "-f", "f32le"])
        variant = np.frombuffer(audio, dtype="<f4")
    elif effect == "bandpass":
        variant = sosfilt(butter(2, params, "bandpass", fs=RATE, output="sos"), samples)
    elif effect == "noise":
        noise = rng.standard_normal(len(samples), dtype=np.float32)
        variant = samples + noise * (original_rms / (10 ** (params[0] / 20) * rms(noise)))
    elif effect == "echo":
        delay = RATE * params[0] // 1000
        variant = samples.copy()
        variant[delay:] += params[1] * samples[:-delay]
    else:
        raise ValueError(f"Okänd ljudvariant {effect}.")

    if not len(samples) * 0.9 <= len(variant) <= len(samples) * 1.1 or not np.isfinite(variant).all():
        raise ValueError(f"Varianten {effect} har oväntad längd eller ogiltig signal.")
    variant = variant[:len(samples)]
    if len(variant) < len(samples):
        variant = np.pad(variant, (0, len(samples) - len(variant)))
    variant_rms = rms(variant)
    if variant_rms:
        variant = variant * min(original_rms / variant_rms, 0.999 / np.max(np.abs(variant)))
    return variant


def variant_features(audio, audio_sha256, split, ffmpeg):
    samples = klang.train.decode_audio(audio).astype("<f4", copy=False)
    rng = np.random.default_rng(int(audio_sha256[:16], 16))
    original_rms = rms(samples)
    features = []
    for effect, train_params, test_params in EFFECTS.values():
        params = train_params if split == "train" else test_params
        variant = modify(samples, effect, params, ffmpeg, rng, original_rms)
        pcm = np.rint(np.clip(variant * 32768, -32768, 32767)).astype("<i2")
        content = io.BytesIO()
        with wave.open(content, "wb") as wav:
            wav.setparams((1, 2, RATE, 0, "NONE", ""))
            wav.writeframes(pcm.tobytes())
        features.append(klang.train.extract_features(content.getvalue()).mean(axis=0))
    return np.stack(features)


def load_baseline(targets, geography_digest, ffmpeg_version):
    index = read_json(klang.RUN / "index-private.json")
    report = read_json(klang.RUN / "report.json")
    plan = report["plan"]
    if (report["status"] != "complete" or index["plan"] != plan or plan["revision"] != klang.REVISION
            or plan["geography_sha256"] != geography_digest or plan["software"] != klang.train.software_binding()
            or plan["ffmpeg"] != ffmpeg_version
            or (plan["epochs"], plan["batch"], plan["seed"]) != (klang.EPOCHS, klang.BATCH, klang.SEED)):
        raise ValueError("Den slutförda Klang-baslinjen matchar inte körmiljön eller koordinatdatasetet.")
    groups = list(klang.eligible_groups(index["groups"], targets))
    rows = [row for _, eligible in groups for row in eligible.values()]
    index_binding = fingerprint(index)
    cached = klang.load_cached_features(klang.RUN, rows, index_binding)
    if len(cached) != len(rows):
        raise ValueError("Klangs originalfeatures saknas eller är skadade. Kör först scripts/train_klang.py.")
    train_set, test_set = klang.split_samples([cached[row["id"]] for row in rows])
    binding = fingerprint({"index": index_binding, "audio": [s["audio_sha256"] for s in train_set]})
    model_bytes = (klang.RUN / "checkpoint.bin").read_bytes()
    state = decode_snapshot(model_bytes)
    expected_steps = klang.EPOCHS * ((len(train_set) + klang.BATCH - 1) // klang.BATCH)
    if state["binding"] != binding or report["checkpoint_binding"] != binding or state["step"] != expected_steps:
        raise ValueError("Klang-baslinjens checkpoint matchar inte träningsurvalet.")
    return groups, train_set, test_set, state, hashlib.sha256(model_bytes).hexdigest(), report


def prepare_variants(directory, groups, items, binding, ffmpeg, *, save=True):
    cached = {}
    for clip_id, (split, sample) in (items.items() if save else ()):
        try:
            record = read_snapshot(klang.feature_path(directory, sample["row"]))
        except (CorruptCheckpoint, FileNotFoundError):
            continue
        features = record["features"]
        if (record["binding"] != binding or record["split"] != split or record["audio_sha256"] != sample["audio_sha256"]
                or features.shape != (len(EFFECTS), len(sample["features"])) or not np.isfinite(features).all()):
            raise ValueError("Sparade ljudvarianter matchar inte körplanen.")
        cached[clip_id] = features

    with TrainingProgress(len(items), description="Ljudvarianter", saved=len(cached)) as progress:
        started = monotonic()
        for group, eligible in groups:
            pending = {offset: row for offset, row in eligible.items()
                       if row["id"] in items and row["id"] not in cached}
            if not pending:
                continue
            with closing(klang.read_audio(group, pending, ffmpeg)) as stream:
                for offset, audio in stream:
                    row = pending[offset]
                    clip_id = row["id"]
                    split, sample = items[clip_id]
                    digest = hashlib.sha256(audio).hexdigest()
                    if digest != sample["audio_sha256"]:
                        raise ValueError("Strömmat ljud matchar inte originalets sparade kontrollsumma.")
                    features = variant_features(audio, digest, split, ffmpeg)
                    if save:
                        save_checkpoint(klang.feature_path(directory, row), {
                            "binding": binding, "audio_sha256": digest, "split": split, "features": features,
                        })
                    cached[clip_id] = features
                    progress.advance(batch_seconds=monotonic() - started)
                    started = monotonic()
    if len(cached) != len(items):
        raise ValueError("Alla valda ljudklipp kunde inte läsas.")
    return cached


def distance_summary(first, second):
    distances = [klang.geography.distance_km(a, b) for a, b in zip(first, second, strict=True)]
    return {"median_km": float(np.median(distances)), "mean_km": float(np.mean(distances)),
            "p90_km": float(np.percentile(distances, 90))}


def compare(state, clean, modified, labels):
    original = klang.predict_coordinates(state, clean)
    outcomes = {"original": {"error": distance_summary(original, labels)}}
    for index, name in enumerate(EFFECTS):
        prediction = klang.predict_coordinates(state, modified[:, index, :])
        outcomes[name] = {"error": distance_summary(prediction, labels),
                          "shift_from_original": distance_summary(prediction, original)}
    return outcomes


def compare_swedia(baseline, augmented, model_hash, *, run_name=None):
    # Use the fixed local benchmark without fetching any further audio.
    if not (nearby.SUITE / "manifest-private.json").is_file():
        return {"status": "missing_local_benchmark"}
    with run_lock(nearby.SUITE):
        rows = nearby.load_suite()
        try:
            samples = [read_snapshot(nearby.SUITE / "features" / f"{fingerprint(row)}.bin") for row in rows]
        except FileNotFoundError:
            return {"status": "missing_local_benchmark"}
        software = klang.train.software_binding()
        for row, sample in zip(rows, samples, strict=True):
            expected = fingerprint({"row": row, "features": klang.train.FEATURE_CONFIG, "software": software})
            if sample["binding"] != expected:
                raise ValueError("SweDias cachade testfeatures matchar inte körmiljön.")
        features = np.stack([sample["features"].mean(axis=0) for sample in samples])
        points = reference_points()
        classes = list(points)
        local = [i for i, row in enumerate(rows) if row["scope"] == "namngivet_närområde"]
        result = {}
        for name, model in (("baseline", baseline), ("augmented", augmented)):
            coordinates = klang.predict_coordinates(model, features)
            predictions = [min(classes, key=lambda town: klang.geography.distance_km(point, points[town]))
                           for point in coordinates]
            result[name] = {"all": nearby.metrics(rows, predictions, classes),
                            "nearby": nearby.metrics([rows[i] for i in local], [predictions[i] for i in local], classes)}
        entry = {"run": run_name or RUN.name, "epochs": klang.EPOCHS, "model_sha256": [model_hash],
                 "suite": "swedia-nearby-v1", "method": "klang_mfcc_clip_mean_nearest_geonames_town_v1",
                 "suite_sha256": fingerprint([{"row": row, "sha256": sample["sha256"]}
                                               for row, sample in zip(rows, samples, strict=True)]),
                 "class_order": classes, "towns": len({row["town"] for row in rows}), **result["augmented"]}
        log = read_json(nearby.LOG) if nearby.LOG.exists() else []
        if not any(all(previous.get(key) == entry[key] for key in ("model_sha256", "suite_sha256", "method"))
                   for previous in log):
            entry["evaluated_at"] = datetime.now(ZoneInfo("Europe/Stockholm")).isoformat()
            write_json(nearby.LOG, log + [entry])
        return {"status": "complete", "class_order": classes, **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true", help="Verifiera ljudvarianter för ett klipp per split.")
    args = parser.parse_args()
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        parser.error("FFmpeg med Rubber Band och libopus behövs på PATH.")
    for name in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(name, klang.train.stop_handler)
    try:
        ffmpeg_details = subprocess.check_output([ffmpeg, "-version"], text=True).splitlines()
        targets, geo_digest = klang.geography_targets()
        groups, train_set, test_set, baseline, baseline_sha, original_report = load_baseline(
            targets, geo_digest, ffmpeg_details[0],
        )
        plan = {**original_report["plan"], "baseline_checkpoint_sha256": baseline_sha,
                "attribution": original_report["plan"]["attribution"] + " och ljudaugmentering",
                "effects": EFFECTS, "schedule": "alternate_original_and_rotating_variant_per_clip",
                "augmentation_ffmpeg": ffmpeg_details,
                "augmentation_source_sha256": {
                    Path(__file__).name: training_source_digest(Path(__file__)),
                    "train_klang.py": hashlib.sha256(Path(klang.__file__).read_bytes()).hexdigest(),
                }}
        binding = fingerprint(plan)
        items = {sample["row"]["id"]: (split, sample)
                 for split, samples in (("train", train_set), ("test", test_set))
                 for sample in (samples[:1] if args.check_only else samples)}
        if args.check_only:
            prepare_variants(RUN, groups, items, binding, ffmpeg, save=False)
            print("Två strömmade original och sex varianter per klipp verifierade. Kontrollkörningen är klar.")
            return
        with run_lock(RUN):
            check_space(RUN)
            print(f"Träning: {len(train_set)} original · test: {len(test_set)} original · "
                  f"{len(EFFECTS)} varianter per klipp.", flush=True)
            variants = prepare_variants(RUN, groups, items, binding, ffmpeg)
            train_x, train_y = klang.arrays(train_set, targets)
            train_variants = np.stack([variants[s["row"]["id"]] for s in train_set])
            augmented = klang.fit(RUN, binding, train_x, train_y, variants=train_variants)
            test_x, test_y = klang.arrays(test_set, targets)
            test_variants = np.stack([variants[s["row"]["id"]] for s in test_set])
            model_hash = hashlib.sha256((RUN / "checkpoint.bin").read_bytes()).hexdigest()
            report = {"status": "complete", "plan": plan, "checkpoint_binding": binding,
                      "splits": original_report["splits"], "label_type": original_report["label_type"],
                      "limitations": original_report["limitations"],
                      "test": {"baseline": compare(baseline, test_x, test_variants, test_y),
                               "augmented": compare(augmented, test_x, test_variants, test_y)},
                      "swedia": compare_swedia(baseline, augmented, model_hash)}
            write_json(RUN / "report.json", report)
            for name in ("baseline", "augmented"):
                km = report["test"][name]["original"]["error"]["median_km"]
                print(f"{name}: medianfel på rena testklipp {km:.1f} km.")
            print(f"Modell: {RUN / 'checkpoint.bin'}")
            print(f"Resultat: {RUN / 'report.json'}")
    except klang.train.StopRequested:
        parser.exit(130, "Avbrutet. Kör samma kommando igen för att återuppta.\n")
    except subprocess.CalledProcessError as error:
        details = error.stderr.decode(errors="replace").strip() if error.stderr else str(error)
        parser.exit(1, f"FFmpeg: {details}\n")
    except (ImportError, OSError, KeyError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"Klang-augmentering: {error}\n")


if __name__ == "__main__":
    main()
