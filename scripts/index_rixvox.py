#!/usr/bin/env python3
"""Räkna potentiella ljudtimmar per granskningstalare över RixVox-v2."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import io
from pathlib import Path
from time import monotonic
from urllib.request import urlopen

from audit_rixvox import REVISION, RixVoxParquet, source_catalogue
from audit_rixvox_upbringing import RUN as UPBRINGING_RUN
from training_progress import TrainingProgress
from training_state import fingerprint, read_json, run_lock, write_json


RUN = Path(__file__).resolve().parents[1] / "runs/rixvox-index-v1"
SWERIK_REVISION = "886131d8338105fac866866913bceb051b50fc4c"
SWERIK = f"https://raw.githubusercontent.com/swerik-project/riksdagen-persons/{SWERIK_REVISION}/data/person.csv"
COLUMNS = ["duration", "speaker_id", "riksdagen_id"]
SHARDS = range(944)


def index_shard(path, size):
    import pyarrow.parquet as pq

    with RixVoxParquet(path, size) as stream, pq.ParquetFile(stream, pre_buffer=True) as parquet:
        rows = parquet.read(columns=COLUMNS, use_threads=False).to_pylist()
        if len(rows) != parquet.metadata.num_rows:
            raise ValueError("RixVox-filen gav ett oväntat antal metadatarader.")
    counts = Counter()
    duration_ms = Counter()
    for row in rows:
        ids = row["speaker_id"] or "", row["riksdagen_id"] or ""
        counts[ids] += 1
        duration_ms[ids] += max(row["duration"] or 0, 0)
    return [[*ids, count, duration_ms[ids]] for ids, count in sorted(counts.items())]


def load_swerik_pairs():
    cache = RUN / "swerik-links.json"
    if cache.exists():
        data = read_json(cache)
        if data["source"] != SWERIK:
            raise ValueError("SWERIK:s sparade ID-kopplingar har en annan källrevision.")
        return data["pairs"]
    with urlopen(SWERIK, timeout=30) as response:
        content = response.read(1024**2 + 1)
        if response.geturl() != SWERIK or len(content) > 1024**2:
            raise ValueError("Oväntat svar för SWERIK:s ID-kopplingar.")
    rows = csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline=""))
    pairs = sorted({(row["person_id"], row["riksdagen_id"]) for row in rows
                    if row["person_id"] and row["riksdagen_id"].isascii() and row["riksdagen_id"].isdecimal()})
    if not pairs:
        raise ValueError("SWERIK:s ID-kopplingar saknas.")
    write_json(cache, {"source": SWERIK, "pairs": pairs})
    return pairs


def coverage(index_rows, swerik_pairs, candidate_ids):
    links = defaultdict(set)
    for speaker, riksdagen in swerik_pairs:
        links[speaker].add(riksdagen)
    for speaker, riksdagen, _, _ in index_rows:
        if speaker and riksdagen:
            links[speaker].add(riksdagen)

    rows = Counter()
    duration = Counter()
    for speaker, riksdagen, count, milliseconds in index_rows:
        possible_ids = links.get(speaker) or {riksdagen or speaker}
        if len(possible_ids) != 1:
            continue
        person, = possible_ids
        if person in candidate_ids:
            rows[person] += count
            duration[person] += milliseconds
    return rows, duration


def scan(shards):
    paths = {number: RUN / "shards" / f"{number:04d}.json" for number in shards}
    binding = fingerprint([REVISION, COLUMNS, Path(__file__).read_text()])
    parts = {}
    for number, path in paths.items():
        if path.exists():
            part = read_json(path)
            if part["binding"] != binding:
                raise ValueError("Sparat RixVox-index hör till en annan granskningsplan.")
            parts[number] = part["rows"]
    with TrainingProgress(len(shards), description="RixVox-index", saved=len(parts)) as progress:
        if len(parts) < len(shards):
            catalogue = source_catalogue()
            started = monotonic()
            with ThreadPoolExecutor(max_workers=6) as workers:
                jobs = {workers.submit(index_shard, **catalogue[number]): number
                        for number in shards if number not in parts}
                try:
                    for job in as_completed(jobs):
                        number = jobs[job]
                        rows = job.result()
                        write_json(paths[number], {"binding": binding, "rows": rows})
                        parts[number] = rows
                        now = monotonic()
                        progress.advance(batch_seconds=now - started)
                        started = now
                finally:
                    for job in jobs:
                        job.cancel()
    return [row for rows in parts.values() for row in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shard", action="append", type=int,
                        help="Begränsa till valda filer mellan 0 och 943. Standard är alla 944.")
    args = parser.parse_args()
    shards = sorted(set(args.shard or SHARDS))
    if any(number not in SHARDS for number in shards):
        parser.error("Välj filnummer mellan 0 och 943.")
    try:
        with run_lock(RUN):
            candidates = read_json(UPBRINGING_RUN / "candidates-private.json")
            ids = {item["riksdagen_id"] for item in candidates if any(
                row["possible_places"] for row in item["evidence"]
            )}
            pairs = load_swerik_pairs()
            index_rows = scan(shards)
            rows, milliseconds = coverage(index_rows, pairs, ids)
            hours = round(milliseconds.total() / 3_600_000, 3)
            total_ms = sum(row[3] for row in index_rows)
            report = {
                "status": "candidate_upper_bound_before_label_review",
                "rixvox_revision": REVISION,
                "swerik_source": SWERIK,
                "shards": shards,
                "metadata_rows": sum(row[2] for row in index_rows),
                "total_hours": round(total_ms / 3_600_000, 3),
                "candidates_with_place_in_transcripts": len(ids),
                "candidate_speakers_with_audio": len(rows),
                "candidate_segments": rows.total(),
                "candidate_hours": hours,
                "candidate_audio_percent": round(100 * milliseconds.total() / total_ms, 4) if total_ms else 0,
            }
            write_json(RUN / "coverage-private.json", {
                person: {"segments": rows[person], "duration_ms": milliseconds[person]} for person in rows
            })
            write_json(RUN / "report.json", report)
            print(f"{len(shards)}/944 filer · {len(rows)} kandidater med RixVox-segment · {hours} möjliga timmar.")
            print(f"Rapport: {RUN / 'report.json'}")
    except KeyboardInterrupt:
        parser.exit(130, "Avbrutet. Kör samma kommando igen för att återuppta från sparade filer.\n")
    except (ImportError, OSError, ValueError, KeyError, RuntimeError) as error:
        parser.exit(1, f"RixVox-index: {error}\n")


if __name__ == "__main__":
    main()
