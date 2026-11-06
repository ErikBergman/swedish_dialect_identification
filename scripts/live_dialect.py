"""Lokal modellprocess för Dialektlyssnaren. Ljud kommer via stdin."""

from contextlib import redirect_stdout
import io
import json
import math
import struct
import sys
import wave

import numpy as np
from scipy.signal import resample_poly

from evaluate_nearby import RUNS, SOURCE, load_models
from self_test import load_cached_features
import train


CLASSES = ["Bara", "Burträsk", "Fole", "Orsa"]
WINDOW_SECONDS = train.FEATURE_CONFIG["window_seconds"]


def classify(samples, rate, states):
    if not np.isfinite(samples).all():
        raise ValueError("Ljudet innehåller ogiltiga sampel.")

    # Kräv minst ungefär en sekund signal över −45 dBFS under fönstret.
    frame_size = rate // 10
    frame_count = len(samples) // frame_size
    frames = samples[:frame_count * frame_size].reshape(frame_count, frame_size)
    if np.count_nonzero(frames.std(axis=1) >= 10**(-45 / 20)) < 10:
        return {"scores": None}

    if rate > 48000:
        target_rate = train.FEATURE_CONFIG["sample_rate"]
        divisor = math.gcd(rate, target_rate)
        samples = resample_poly(samples, target_rate // divisor, rate // divisor)
        rate = target_rate
    pcm = np.rint(np.clip(samples * 32768, -32768, 32767)).astype("<i2")
    audio = io.BytesIO()
    with wave.open(audio, "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", ""))
        wav.writeframes(pcm.tobytes())
    features = train.extract_features(audio.getvalue())
    scores = np.mean([
        state["model"].predict_proba(state["scaler"].transform(features)).mean(axis=0)
        for state in states
    ], axis=0)
    return {"scores": dict(zip(CLASSES, scores.tolist(), strict=True))}


def serve(stream, send, states):
    # Each request is a little-endian uint32 sample rate and ten seconds of mono float32 PCM.
    while header := stream.read(4):
        if len(header) != 4:
            raise ValueError("Ofullständig ljudheader.")
        rate, = struct.unpack("<I", header)
        if not 8000 <= rate <= 192000:
            raise ValueError("Samplingsfrekvensen stöds inte.")
        size = rate * WINDOW_SECONDS * 4
        audio = stream.read(size)
        if len(audio) != size:
            raise ValueError("Ofullständigt ljudfönster.")
        send(classify(np.frombuffer(audio, dtype="<f4"), rate, states))


def main():
    def send(message):
        print(json.dumps(message, ensure_ascii=False, allow_nan=False), flush=True)

    try:
        with redirect_stdout(sys.stderr):
            states, _ = load_models(RUNS / "swedia-long-300-v1", load_cached_features(SOURCE))
            if any(state["model"].classes_.tolist() != CLASSES for state in states):
                raise ValueError("Modellens områdesklasser avviker.")
        send({"ready": True})
        serve(sys.stdin.buffer, send, states)
    except (OSError, KeyError, ValueError, RuntimeError) as error:
        send({"error": str(error)})
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
