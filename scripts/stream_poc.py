#!/usr/bin/env python3
"""Litet Koofr-POC utan externa Pythonberoenden eller lokal ljudcache."""

import argparse
import array
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time
import wave

MIB = 1024**2
RESERVE = 8 * 1024**3
MAX_OBJECT = 4 * MIB
FLAGS = ["--buffer-size", "64Ki", "--max-buffer-memory", "1Mi",
         "--transfers", "1", "--checkers", "1", "--multi-thread-streams", "0",
         "--timeout", "20s", "--contimeout", "10s", "--retries", "1",
         "--low-level-retries", "2", "--stats", "0"]


def atomic_json(path, value):
    path = Path(path)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


def check_disk(path):
    free = shutil.disk_usage(path).free
    if free < RESERVE:
        raise RuntimeError("Mindre än 8 GiB ledigt; pausa piloten.")
    return free


def command(*args):
    return ["rclone", *args, *FLAGS]


def audio_summary(data):
    """Versionssatta enkla signalmått; inga ML-features eller dialektetiketter."""
    with wave.open(io.BytesIO(data), "rb") as wav:
        if wav.getsampwidth() != 2 or wav.getcomptype() != "NONE":
            raise ValueError("POC kräver okomprimerad 16-bitars PCM WAV.")
        samples = array.array("h", wav.readframes(wav.getnframes()))
        if sys.byteorder != "little":
            samples.byteswap()
        expected = wav.getnframes() * wav.getnchannels()
        if not samples or len(samples) != expected:
            raise ValueError("Tomt eller trunkerat WAV-innehåll.")
        return {"version": "pcm16-summary-v1", "frames": wav.getnframes(),
                "sample_rate_hz": wav.getframerate(), "channels": wav.getnchannels(),
                "duration_seconds": wav.getnframes() / wav.getframerate(),
                "rms": math.sqrt(sum(x*x for x in samples) / len(samples)) / 32768,
                "peak": max(abs(x) for x in samples) / 32768}


def stream_object(remote, size, interrupt_after=None):
    """Läs ett exakt objekt; SIGTERM simulerar avbrott efter ett begränsat antal byte."""
    if not 0 < size <= MAX_OBJECT:
        raise ValueError("Objektet överskrider POC-gränsen 4 MiB.")
    started = time.monotonic()
    # stderr går direkt till terminalen; inga stora loggar eller dold ljudcache.
    process = subprocess.Popen(command("cat", remote), stdout=subprocess.PIPE)
    content = io.BytesIO()
    try:
        while block := process.stdout.read(min(65536, size + 1 - content.tell())):
            content.write(block)
            if content.tell() > size:
                raise ValueError("Fjärrstorleken överskrider manifestet.")
            if interrupt_after and content.tell() >= interrupt_after:
                process.terminate()
                process.wait(timeout=5)
                raise InterruptedError(f"Avbröt efter {content.tell()} byte; inget resultat sparat.")
        if process.wait(timeout=30) != 0:
            raise RuntimeError("rclone cat misslyckades; objektet måste köras om.")
        if content.tell() != size:
            raise ValueError("Ofullständig överföring.")
        return content.getvalue(), time.monotonic() - started
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        process.stdout.close()


def consume(manifest_path, state_path, interrupt_after=None):
    manifest_path, state_path = Path(manifest_path), Path(state_path)
    check_disk(state_path.parent)
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes)
    if manifest.get("uploaded") is False:
        raise ValueError("Endast granskat kandidatmanifest; objekten är inte uppladdade.")
    if interrupt_after is not None and interrupt_after <= 0:
        raise ValueError("Avbrottsgränsen måste vara positiv.")
    revision = hashlib.sha256(manifest_bytes).hexdigest()
    state = {"manifest_sha256": revision, "results": {}}
    if state_path.exists():
        state = json.loads(state_path.read_text())
        if state["manifest_sha256"] != revision:
            raise ValueError("Manifest ändrat; välj en ny resultatfil.")
    items = manifest["objects"]
    ids = [item["id"] for item in items]
    if len(ids) != len(set(ids)):
        raise ValueError("Dubblerade objekt-ID:n.")
    transferred = 0
    started = time.monotonic()
    for item in items:
        if item["id"] in state["results"]:
            continue
        check_disk(state_path.parent)
        content, seconds = stream_object(item["remote"], item["bytes"], interrupt_after)
        transferred += len(content)
        digest = hashlib.sha256(content).hexdigest()
        if digest != item["sha256"]:
            raise ValueError("Kontrollsumman avviker; inget resultat sparat.")
        summary = audio_summary(content)
        if summary != item["local_control"]:
            raise ValueError("Signalmått avviker från lokal kontroll.")
        state["results"][item["id"]] = {"sha256": digest, "summary": summary,
                                               "bytes": len(content), "seconds": seconds}
        atomic_json(state_path, state)
        del content
    scale = 1 if sys.platform == "darwin" else 1024
    rss_bound = scale * (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss +
                         resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    report = {"completed": len(state["results"]), "transferred_bytes_this_run": transferred,
              "seconds": time.monotonic() - started, "rss_upper_bound_bytes": rss_bound,
              "local_audio_cache_bytes": 0, "free_disk_bytes_after": check_disk(state_path.parent)}
    print(json.dumps(report, indent=2))
    if rss_bound > 256 * MIB:
        raise RuntimeError("Uppmätt RSS-övre gräns överstiger pilotmålet 256 MiB.")
    return report


def upload_bytes(content, destination):
    if len(content) > MAX_OBJECT:
        raise ValueError("För stort objekt.")
    subprocess.run(command("rcat", destination, "--size", str(len(content)), "--immutable"),
                   input=content, check=True)


def synthetic(path, remote):
    check_disk(path.parent)
    out = io.BytesIO()
    # Deterministiskt testljud; inga mänskliga röster.
    with wave.open(out, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        block = array.array("h", (int(8192 * math.sin(2*math.pi*440*i/16000))
                                 for i in range(16000)))
        if sys.byteorder != "little":
            block.byteswap()
        for _ in range(64):
            wav.writeframesraw(block.tobytes())
    content = out.getvalue()
    upload_bytes(content, remote)
    atomic_json(path, {"source": "synthetic-440hz-v1", "objects": [
        {"id": "synthetic-001", "remote": remote, "bytes": len(content),
         "sha256": hashlib.sha256(content).hexdigest(), "local_control": audio_summary(content)}]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    seed = sub.add_parser("synthetic")
    seed.add_argument("manifest", type=Path)
    seed.add_argument("remote", help="Ny unik objektväg i projektets isolerade Koofr-mapp")
    run = sub.add_parser("consume")
    run.add_argument("manifest", type=Path)
    run.add_argument("state", type=Path)
    run.add_argument("--interrupt-after", type=int)
    args = parser.parse_args()
    if args.action == "synthetic":
        synthetic(args.manifest, args.remote)
    else:
        consume(args.manifest, args.state, args.interrupt_after)


if __name__ == "__main__":
    main()
