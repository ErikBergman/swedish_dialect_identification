"""Bygg ett begränsat, återupptagbart RixVox-urval för lokal träning."""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import io
import re
from time import monotonic
import wave

import numpy as np

from audit_rixvox import REVISION, RixVoxParquet, source_catalogue
import index_rixvox as index
import train
from train_klang_augmented import ffmpeg_pipe
from training_progress import TrainingProgress
from training_state import (CorruptCheckpoint, fingerprint, read_json, read_snapshot,
                            save_checkpoint, write_json)


MAX_FILES_PER_SPEAKER = 3
MAX_CLIPS_PER_SPEAKER = 12
MAX_CLIPS_PER_SPEECH = 3
MAX_AUDIO_GROUPS_PER_SPEAKER = 2
MAX_AUDIO_GROUP_BYTES = 110 * 1024**2
MAX_CLIP_BYTES = 2 * 1024**2
LANGUAGE_MIN = 0.90
WER_MAX = 0.50
DURATION_MS = (6000, 30000)
COLUMNS = ["speaker_id", "riksdagen_id", "speech_id", "protocol_id", "date_approx", "duration",
           "is_silence", "lang_prob_sv", "wer_whisper", "text"]
UPBRINGING = re.compile(r"\b(?:uppvux\w*|uppväxt\w*|barndom\w*|växte\s+upp|vuxit\s+upp)\b", re.I)


def input_plan(review, evidence, geography_digest):
    report = read_json(review / "report.json")
    corpus = read_json(index.RUN / "report.json")
    evidence_content = (evidence / "candidates-private.json").read_bytes()
    if (report["rixvox_revision"] != REVISION or corpus["rixvox_revision"] != REVISION
            or corpus["shards"] != list(index.SHARDS)
            or report["source_hashes"]["coordinates"] != geography_digest
            or report["source_hashes"]["candidate_index"] != hashlib.sha256(evidence_content).hexdigest()
            or report["source_hashes"]["rixvox_index"] != hashlib.sha256((index.RUN / "report.json").read_bytes()).hexdigest()):
        raise ValueError("RixVox-granskningen, ljudindexet och koordinaterna hör inte ihop.")
    approved = [row for row in read_json(review / "reviews-private.json") if row["band"] == "core_0_50_km"]
    people = {row["riksdagen_id"]: {k: row[k] for k in ("area", "precision", "reference_point_wgs84")}
              for row in approved}
    if len(approved) != len(people) or Counter(row["area"] for row in people.values()) != {"Bara": 6, "Fole": 2}:
        raise ValueError("Den första körningen kräver de åtta granskade närtalarna.")
    for row in people.values():
        latitude, longitude = row["reference_point_wgs84"]
        if not 55 <= latitude <= 70 or not 10 <= longitude <= 25:
            raise ValueError("En granskad referenspunkt ligger utanför det förväntade området.")
    dates = {row["riksdagen_id"]: sorted({e["date"] for e in row["evidence"]})
             for row in read_json(evidence / "candidates-private.json") if row["riksdagen_id"] in people}

    # All eight candidates have direct Riksdag IDs in the modern partitions.
    # Limit this first experiment to that namespace and to dated debate rows.
    per_person = defaultdict(list)
    for number in index.SHARDS:
        part = read_json(index.RUN / "shards" / f"{number:04d}.json")
        for speaker, riksdagen, count, _ in part["rows"]:
            if speaker == riksdagen and speaker in people:
                per_person[speaker].append((count, number))
    if set(per_person) != set(people):
        raise ValueError("En granskad talare saknar direkt länkade segment.")
    files = sorted({number for entries in per_person.values()
                    for _, number in sorted(entries, key=lambda pair: (-pair[0], pair[1]))[:MAX_FILES_PER_SPEAKER]})
    return people, dates, files


def open_file(item):
    import pyarrow.parquet as pq

    stream = RixVoxParquet(item["path"], item["size"])
    try:
        parquet = pq.ParquetFile(stream, pre_buffer=True)
    except BaseException:
        stream.close()
        raise
    return stream, parquet


def metadata_rows(item, people, dates):
    stream, parquet = open_file(item)
    with stream, parquet:
        table = parquet.read(columns=COLUMNS, use_threads=False)
        rows = table.to_pylist()
        # A speech at a shard edge may continue into a neighbouring shard.
        excluded = {rows[0]["speech_id"], rows[-1]["speech_id"]}
        retained = []
        absolute = 0
        for group in range(parquet.num_row_groups):
            count = parquet.metadata.row_group(group).num_rows
            for offset, row in enumerate(rows[absolute:absolute + count]):
                person = row["riksdagen_id"]
                if person not in people or row["speaker_id"] != person:
                    continue
                speech, protocol = row["speech_id"] or "", row["protocol_id"] or ""
                if not re.fullmatch(r"[A-Za-z0-9]+", protocol) or not re.fullmatch(re.escape(protocol) + r"-\d+", speech):
                    continue
                date = row["date_approx"]
                day = date.date().isoformat() if date is not None else None
                if day in dates.get(person, ()) or UPBRINGING.search(row["text"] or ""):
                    excluded.add(speech)
                wer = row["wer_whisper"]
                length = row["duration"] or 0
                if (day and row["is_silence"] is False and row["text"] and DURATION_MS[0] <= length <= DURATION_MS[1]
                        and (row["lang_prob_sv"] or 0) >= LANGUAGE_MIN and wer is not None and 0 <= wer <= WER_MAX):
                    retained.append({"person": person, "speech": speech, "date": day, "duration_ms": length,
                                     "group": group, "offset": offset})
            absolute += count
    return {"rows": retained, "excluded_speeches": sorted(s for s in excluded if s)}


def metadata(directory, files, catalogue, people, dates, binding):
    parts = {}
    for number in files:
        path = directory / "metadata" / f"{number:04d}.json"
        if path.exists():
            part = read_json(path)
            if part["binding"] != binding:
                raise ValueError("Sparad RixVox-metadata hör till en annan körplan.")
            parts[number] = part
    missing = [number for number in files if number not in parts]
    with TrainingProgress(len(files), description="RixVox-metadata", saved=len(parts)) as progress:
        with ThreadPoolExecutor(max_workers=4) as workers:
            started = monotonic()
            jobs = {workers.submit(metadata_rows, catalogue[n], people, dates): n for n in missing}
            try:
                for job in as_completed(jobs):
                    number = jobs[job]
                    part = {"binding": binding, **job.result()}
                    write_json(directory / "metadata" / f"{number:04d}.json", part)
                    parts[number] = part
                    now = monotonic()
                    progress.advance(batch_seconds=now - started)
                    started = now
            finally:
                for job in jobs:
                    job.cancel()
    return parts


def choose_clips(parts, people):
    exclusions = {speech for part in parts.values() for speech in part["excluded_speeches"]}
    grouped = defaultdict(lambda: defaultdict(list))
    for shard, part in parts.items():
        for row in part["rows"]:
            if row["speech"] not in exclusions:
                grouped[row["person"]][shard, row["group"]].append({**row, "shard": shard})
    selected = []
    for person in people:
        by_group = grouped[person]
        # Favour groups that cover more speeches. Cap both group reads and repeated content.
        ordered = sorted(by_group.values(), key=lambda rows: (-len({r["speech"] for r in rows}),
                                                               -len(rows), rows[0]["shard"], rows[0]["group"]))
        counts = Counter()
        picked = []
        for group in ordered[:MAX_AUDIO_GROUPS_PER_SPEAKER]:
            for row in sorted(group, key=lambda item: fingerprint([REVISION, item])):
                if counts[row["speech"]] < MAX_CLIPS_PER_SPEECH and len(picked) < MAX_CLIPS_PER_SPEAKER:
                    picked.append(row)
                    counts[row["speech"]] += 1
        selected.extend(picked)
    return sorted(selected, key=lambda row: (row["shard"], row["group"], row["offset"]))


def decode_clip(audio, duration, ffmpeg):
    if not audio or len(audio) > MAX_CLIP_BYTES or audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
        raise ValueError("Oväntad storlek eller WAV-header för RixVox-klippet.")
    pcm = ffmpeg_pipe(ffmpeg, audio, ["-f", "wav"], ["-t", "32", "-ar", "16000", "-ac", "1", "-f", "s16le"])
    if abs(len(pcm) / 32 - duration) > 350:
        raise ValueError("Den avkodade klipplängden avviker från metadatan.")
    stream = io.BytesIO()
    with wave.open(stream, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", ""))
        wav.writeframes(pcm)
    return stream.getvalue()


def audio_features(directory, selected, catalogue, binding, ffmpeg, *, save=True):
    pending = defaultdict(list)
    results = {}
    for row in selected:
        key = fingerprint(row)
        path = directory / "features" / f"{key}.bin"
        try:
            entry = read_snapshot(path) if save else None
        except (CorruptCheckpoint, FileNotFoundError):
            entry = None
        if entry is None:
            pending[row["shard"], row["group"]].append((key, path, row))
        elif entry["binding"] != binding or entry["row"] != row:
            raise ValueError("Sparade RixVox-features hör till en annan körplan.")
        else:
            results[key] = entry
    with TrainingProgress(len(selected), description="RixVox-ljudfeatures", saved=len(results)) as progress:
        started = monotonic()
        for (shard, group), items in sorted(pending.items()):
            stream, parquet = open_file(catalogue[shard])
            with stream, parquet:
                meta = parquet.metadata.row_group(group)
                audio_columns = [meta.column(i) for i in range(meta.num_columns)
                                 if meta.column(i).path_in_schema == "audio.bytes"]
                if (len(audio_columns) != 1 or meta.num_rows > 100
                        or max(audio_columns[0].total_compressed_size,
                               audio_columns[0].total_uncompressed_size) > MAX_AUDIO_GROUP_BYTES):
                    raise ValueError("RixVox-ljudgruppen överskrider RAM-budgeten.")
                table = parquet.read_row_group(group, columns=["audio", "riksdagen_id", "speech_id", "duration"],
                                               use_threads=False)
                for key, path, row in items:
                    offset = row["offset"]
                    if (table["riksdagen_id"][offset].as_py(), table["speech_id"][offset].as_py(),
                            table["duration"][offset].as_py()) != (row["person"], row["speech"], row["duration_ms"]):
                        raise ValueError("RixVox-ljudraden matchar inte det sparade urvalet.")
                    audio = table["audio"][offset].as_py()["bytes"]
                    wav = decode_clip(audio, row["duration_ms"], ffmpeg)
                    signal = train.decode_audio(wav)
                    frames = signal[:len(signal) // 1600 * 1600].reshape(-1, 1600)
                    usable = np.count_nonzero(frames.std(axis=1) >= 10**(-45 / 20)) >= 20
                    entry = {"binding": binding, "row": row,
                             "audio_sha256": hashlib.sha256(wav).hexdigest(),
                             "source_sha256": hashlib.sha256(audio).hexdigest(),
                             "features": train.extract_features(wav).mean(axis=0) if usable else None}
                    if save:
                        save_checkpoint(path, entry)
                    results[key] = entry
                    now = monotonic()
                    progress.advance(batch_seconds=now - started)
                    started = now
                del table
    return [results[fingerprint(row)] for row in selected]
