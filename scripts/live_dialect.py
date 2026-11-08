"""Lokal Klang-process för Dialektlyssnaren. Ljud kommer via stdin."""

from collections import deque
import io
import json
import math
import struct
import sys
from time import monotonic
import wave

import numpy as np
from scipy.signal import resample_poly

import build_geography as geography
import train
from train_klang import RUN
from training_state import read_json, read_snapshot


TOWNS = {"Bara": "1263", "Burträsk": "2482", "Fole": "0980", "Orsa": "2034"}
WINDOW_SECONDS = train.FEATURE_CONFIG["window_seconds"]
ASSESSMENT_WINDOWS = 3
HISTORY_TIMEOUT = 40  # Seconds between block ends, including the next ten-second block.


def load_model():
    report = read_json(RUN / "report.json")
    state = read_snapshot(RUN / "checkpoint.bin")
    plan = report["plan"]
    batches = math.ceil(report["splits"]["train"]["clips"] / plan["batch"])
    if (report["status"] != "complete" or state["binding"] != report["checkpoint_binding"]
            or state["step"] != plan["epochs"] * batches):
        raise ValueError("Klang-checkpointen matchar inte den slutförda träningsrapporten.")
    if plan["software"] != train.software_binding() or len(state["models"]) != 2:
        raise ValueError("Klang-modellen matchar inte projektets träningsmiljö.")
    return state


def reference_points():
    points = {}
    for name, municipality in TOWNS.items():
        result = geography.lookup(geography.DIRECTORY, "place", name, municipality)
        if result["status"] != "matched":
            raise ValueError(f"Referenspunkten för {name} saknas eller är tvetydig.")
        row, = result["matches"]
        points[name] = geography.coordinates(row["latitude"], row["longitude"])
    return points


def window_features(samples, rate):
    if not np.isfinite(samples).all():
        raise ValueError("Ljudet innehåller ogiltiga sampel.")

    # Require roughly three seconds of signal above −45 dBFS in this block.
    frame_size = rate // 10
    frame_count = len(samples) // frame_size
    frames = samples[:frame_count * frame_size].reshape(frame_count, frame_size)
    if np.count_nonzero(frames.std(axis=1) >= 10**(-45 / 20)) < 30:
        return None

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
    return train.extract_features(audio.getvalue()).mean(axis=0)


def assess(features, state, points):
    x = state["feature_scaler"].transform([features])
    point, = state["target_scaler"].inverse_transform(
        np.column_stack([model.predict(x) for model in state["models"]]))
    latitude, longitude = np.clip(point, [-90, -180], [90, 180]).tolist()
    point = geography.coordinates(latitude, longitude)
    return {"latitude": latitude, "longitude": longitude,
            "distances_km": {name: geography.distance_km(point, town) for name, town in points.items()}}


class ListeningWindow:
    def __init__(self, state, points):
        self.state = state
        self.points = points
        self.recent = deque(maxlen=ASSESSMENT_WINDOWS)
        self.last_signal = None

    def push(self, samples, rate, now):
        if self.last_signal is not None and now - self.last_signal >= HISTORY_TIMEOUT:
            self.recent.clear()
        features = window_features(samples, rate)
        assessment = None
        if features is not None:
            self.last_signal = now
            self.recent.append(features)
            if len(self.recent) == ASSESSMENT_WINDOWS:
                assessment = assess(np.mean(self.recent, axis=0), self.state, self.points)
        return {"collected_windows": len(self.recent), "low_signal": features is None,
                "assessment": assessment}


def serve(stream, send, window):
    # Each request is a little-endian uint32 rate and ten seconds of mono float32 PCM.
    while header := stream.read(4):
        if len(header) != 4:
            raise ValueError("Ofullständig ljudheader.")
        rate, = struct.unpack("<I", header)
        if not 8000 <= rate <= 192000:
            raise ValueError("Samplingsfrekvensen stöds inte.")
        size = rate * WINDOW_SECONDS * 4
        audio = stream.read(size)
        if len(audio) != size:
            raise ValueError("Ofullständigt ljudblock.")
        send(window.push(np.frombuffer(audio, dtype="<f4"), rate, monotonic()))


def main():
    def send(message):
        print(json.dumps(message, ensure_ascii=False, allow_nan=False), flush=True)

    try:
        window = ListeningWindow(load_model(), reference_points())
        send({"ready": True, "window_seconds": WINDOW_SECONDS, "required_windows": ASSESSMENT_WINDOWS})
        serve(sys.stdin.buffer, send, window)
    except (OSError, KeyError, ValueError, RuntimeError) as error:
        send({"error": str(error)})
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
