#!/usr/bin/env python3
"""Sök efter belägg för uppväxtort i RixVox och räkna tillgängliga talminuter."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from time import monotonic
from urllib.request import urlopen

import build_geography as geography
from klang_stream import BLOCK_BYTES, RemoteParquet
from training_progress import TrainingProgress
from training_state import fingerprint, read_json, run_lock, write_json


REVISION = "1f5f37f5ec8740eae318eeae7bf190074454d0d1"
LEGACY_SOURCE_DIGEST = "7bef0572026c2c0982a2d6f011284a1b0034ffda1812e4a3cdb5da755caa02db"
HUB = "https://huggingface.co"
REPOSITORY = "KBLab/rixvox-v2"
TREE = f"{HUB}/api/datasets/{REPOSITORY}/tree/{REVISION}/data?limit=1000"
DOWNLOAD = f"{HUB}/datasets/{REPOSITORY}/resolve/{REVISION}/"
DEFAULT_SHARDS = [900, 914, 928, 942]
RUN = Path(__file__).resolve().parents[1] / "runs/rixvox-metadata-v1"
COLUMNS = ["text", "speaker_id", "speech_id", "protocol_id", "duration", "year"]
UPBRINGING = re.compile(
    r"\bjag\s+(?:är\s+(?:född\s+och\s+)?uppvuxen|växte\s+upp)\s+(?:i|på)\s+([^.!?;:\n]{1,100})",
    re.IGNORECASE,
)
PLACE_WORD = re.compile(r"[^\W\d_]+(?:-[^\W\d_]+)*", re.UNICODE)


class RixVoxParquet(RemoteParquet):
    def __init__(self, path, size):
        self.url = DOWNLOAD + path
        self.size = size
        self.position = 0


def source_catalogue():
    with urlopen(TREE, timeout=30) as response:
        if response.geturl() != TREE:
            raise ValueError("Oväntad omdirigering för RixVox-katalogen.")
        data = response.read(1024**2 + 1)
    if len(data) > 1024**2:
        raise ValueError("RixVox-katalogen överskrider 1 MiB.")
    entries = json.loads(data)
    files = {}
    for item in entries:
        name = re.fullmatch(r"data/rixvox_([0-9]{4})\.parquet", item.get("path", ""))
        if name:
            size = item["size"]
            if not 0 < size < 4 * 1024**3:
                raise ValueError("Oväntad storlek på RixVox-filen.")
            files[int(name.group(1))] = {"path": item["path"], "size": size}
    if set(files) != set(range(944)):
        raise ValueError("RixVox-katalogen matchar inte den låsta revisionen.")
    return files


def load_places():
    manifest = read_json(geography.DIRECTORY / "manifest.json")
    content = (geography.DIRECTORY / "locations.csv").read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    if digest != manifest["csv_sha256"]:
        raise ValueError("Bygg om koordinatdatasetet med scripts/build_geography.py.")
    places = defaultdict(list)
    for row in csv.DictReader(io.StringIO(content.decode("utf-8"), newline="")):
        if row["kind"] == "place":
            places[row["key"]].append({key: row[key] for key in ("name", "municipality_code", "source_id")})
    return places, digest


def place_candidates(fragment, places):
    words = list(PLACE_WORD.finditer(fragment))
    if not words or words[0].start() != 0:
        return []
    for match in reversed(words[:6]):
        options = places.get(geography.place_key(fragment[:match.end()]))
        if options:
            return options
    return []


def summarize_rows(rows, places):
    durations = Counter()
    evidence = []
    for row in rows:
        speaker, speech = row["speaker_id"], row["speech_id"]
        if not speaker or not speech:
            continue
        duration = row["duration"] or 0
        if duration > 0:
            durations[speaker, speech] += duration
        for match in UPBRINGING.finditer(row["text"] or ""):
            evidence.append({"speaker_id": speaker, "speech_id": speech, "protocol_id": row["protocol_id"],
                             "year": row["year"], "excerpt": match.group(0),
                             "possible_places": place_candidates(match.group(1), places)})
    return {"rows": len(rows), "duration_ms": [[speaker, speech, duration]
                                               for (speaker, speech), duration in sorted(durations.items())],
            "evidence": evidence}


def audit_shard(path, size, places):
    import pyarrow.parquet as pq

    with RixVoxParquet(path, size) as stream, pq.ParquetFile(
            stream, buffer_size=BLOCK_BYTES, pre_buffer=True) as source:
        rows = source.read(columns=COLUMNS, use_threads=False).to_pylist()
        if len(rows) != source.metadata.num_rows:
            raise ValueError("RixVox-filen gav ett oväntat antal metadatarader.")
    return summarize_rows(rows, places)


def candidates(parts):
    durations = Counter()
    evidence = defaultdict(dict)
    for part in parts:
        for speaker, speech, milliseconds in part["duration_ms"]:
            durations[speaker, speech] += milliseconds
        for row in part["evidence"]:
            evidence[row["speaker_id"]][row["speech_id"], row["excerpt"]] = row
    excluded = {(speaker, row["speech_id"]) for speaker, rows in evidence.items() for row in rows.values()}
    available = Counter()
    for (speaker, speech), milliseconds in durations.items():
        if speaker in evidence and (speaker, speech) not in excluded:
            available[speaker] += milliseconds
    return [{"speaker_id": speaker, "review_status": "needs_manual_verification",
             "other_speech_seconds": available[speaker] / 1000, "evidence": list(rows.values())}
            for speaker, rows in sorted(evidence.items())]


def load_cached_part(path, binding, legacy_binding):
    part = read_json(path)
    if part["binding"] == legacy_binding and "seconds" in part:
        # The previous cache stored the raw Parquet values under a misleading name.
        part["duration_ms"] = part.pop("seconds")
        part["binding"] = binding
        write_json(path, part)
    if part["binding"] != binding or "duration_ms" not in part:
        raise ValueError("Sparad RixVox-metadata hör till en annan körplan.")
    return part


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard", action="append", type=int,
                        help="Välj en RixVox-fil mellan 0 och 943. Kan upprepas.")
    args = parser.parse_args()
    shards = sorted(set(args.shard or DEFAULT_SHARDS))
    if len(shards) > 12 or not all(0 <= number < 944 for number in shards):
        parser.error("Välj högst 12 filer med nummer mellan 0 och 943 per körning.")
    try:
        with run_lock(RUN):
            places, geo_digest = load_places()
            binding = fingerprint([REVISION, geo_digest, hashlib.sha256(Path(__file__).read_bytes()).hexdigest()])
            legacy_binding = fingerprint([REVISION, geo_digest, LEGACY_SOURCE_DIGEST])
            paths = {number: RUN / "shards" / f"{number:04d}.json" for number in shards}
            parts = {}
            for number, path in paths.items():
                if path.exists():
                    parts[number] = load_cached_part(path, binding, legacy_binding)
            with TrainingProgress(len(shards), description="RixVox-metadata", saved=len(parts)) as progress:
                if len(parts) < len(shards):
                    catalogue = source_catalogue()
                    for number in shards:
                        if number not in parts:
                            started = monotonic()
                            part = audit_shard(**catalogue[number], places=places)
                            part["binding"] = binding
                            write_json(paths[number], part)
                            parts[number] = part
                            progress.advance(batch_seconds=monotonic() - started)
            results = candidates(parts.values())
            candidate_seconds = sum(row["other_speech_seconds"] for row in results)
            report = {"revision": REVISION, "shards": shards,
                      "metadata_rows": sum(part["rows"] for part in parts.values()),
                      "candidate_speakers": len(results),
                      "candidates_with_other_speech": sum(row["other_speech_seconds"] > 0 for row in results),
                      "candidate_seconds": round(candidate_seconds, 3),
                      "candidate_hours": round(candidate_seconds / 3600, 3),
                      "status": "awaiting_label_review"}
            write_json(RUN / "candidates-private.json", results)
            write_json(RUN / "report.json", report)
            print(f"{report['metadata_rows']} segment · {len(results)} talarkandidater · "
                  f"{report['candidate_hours']} timmar övriga anföranden i urvalet.")
            print(f"Rapport: {RUN / 'report.json'}")
    except KeyboardInterrupt:
        parser.exit(130, "Avbrutet. Kör samma kommando igen för att återuppta.\n")
    except (ImportError, OSError, ValueError, KeyError, RuntimeError) as error:
        parser.exit(1, f"RixVox: {error}\n")


if __name__ == "__main__":
    main()
