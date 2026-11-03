#!/usr/bin/env python3
"""Importera exakt tre NST-klipp från ett begränsat arkivprefix till Koofr."""

import argparse
import csv
from collections import Counter, defaultdict
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import resource
import sys
import tarfile
import urllib.request
import zipfile

from stream_poc import MAX_OBJECT, MIB, atomic_json, audio_summary, check_disk, upload_bytes

BASE = "https://www.nb.no/sbfil/talegjenkjenning/16kHz_2020/se_2020/"
AUDIO_URL = BASE + "lydfiler_16_1.tar.gz"
METADATA_SHA256 = "94993f25e3cc9415a465dbdb1529a300aca3dc24e0a29cdfb112d153be06f1bc"
AUDIO_ETAG = '"5f74742c-78ef96595"'
PREFIX_LIMIT = 8 * MIB


class LimitedReader:
    """Stoppa även om server eller dekomprimering överskrider vald bytegräns."""
    def __init__(self, raw, limit):
        self.raw, self.limit, self.count = raw, limit, 0

    def read(self, size=-1):
        remaining = self.limit - self.count
        if remaining <= 0:
            raise ValueError("Strömgränsen nådd innan urvalet hittades.")
        data = self.raw.read(min(remaining, size) if size >= 0 else remaining)
        self.count += len(data)
        return data


def read_prefix():
    request = urllib.request.Request(AUDIO_URL, headers={
        "Range": f"bytes=0-{PREFIX_LIMIT-1}", "If-Match": AUDIO_ETAG,
        "Accept-Encoding": "identity"})
    selected = []
    with urllib.request.urlopen(request, timeout=20) as response:
        if response.status != 206 or not response.headers.get("Content-Range", "").startswith("bytes 0-"):
            raise ValueError("Servern måste erbjuda begränsad HTTP Range; ingen fullhämtning tillåts.")
        if int(response.headers.get("Content-Length", PREFIX_LIMIT + 1)) > PREFIX_LIMIT:
            raise ValueError("För stort HTTP-svar.")
        if response.headers.get("ETag") != AUDIO_ETAG:
            raise ValueError("Källrevisionen har ändrats; granska den på nytt.")
        compressed = LimitedReader(response, PREFIX_LIMIT)
        expanded = LimitedReader(gzip.GzipFile(fileobj=compressed), 32 * MIB)
        # Ingen extractall eller lokal arkiv-/ljudfil. Endast reguljära WAV-medlemmar.
        with tarfile.open(fileobj=expanded, mode="r|") as archive:
            for member in archive:
                if not member.isfile() or not member.name.lower().endswith(".wav"):
                    continue
                if not 0 < member.size <= MAX_OBJECT:
                    raise ValueError("Ett av de första WAV-objekten är för stort.")
                content = archive.extractfile(member).read(member.size + 1)
                if len(content) != member.size:
                    raise ValueError("Trunkerad arkivmedlem.")
                summary = audio_summary(content)
                if summary["sample_rate_hz"] != 16000 or summary["channels"] != 1:
                    raise ValueError("Oväntat NST-kanalformat.")
                selected.append((member.name, content, summary))
                if len(selected) == 3:
                    break
        if len(selected) != 3:
            raise ValueError("Hittade inte exakt tre klipp inom strömgränserna.")
        return selected, {"compressed_bytes_read": compressed.count,
                          "expanded_bytes_read": expanded.count,
                          "http_requested_max_bytes": PREFIX_LIMIT}


def inspect_metadata(path, filenames):
    with path.open("rb") as raw:
        if hashlib.file_digest(raw, "sha256").hexdigest() != METADATA_SHA256:
            raise ValueError("Metadatans SHA-256 avviker från granskad version.")
    found = {}
    speakers, station_speakers = defaultdict(set), defaultdict(set)
    count = 0
    with zipfile.ZipFile(path) as zipped, zipped.open("NST_se.csv") as raw:
        # CSV på 239 MB läses radvis; den packas aldrig upp till disk.
        for row in csv.DictReader(io.TextIOWrapper(raw, encoding="utf-8-sig")):
            regions = (row["Region_of_Birth"], row["Region_of_Youth"])
            speakers[row["Speaker_ID"]].add(regions)
            station_speakers[(row["station"], row["Speaker_ID"])].add(regions)
            count += 1
            name = row["filename_channel_1"]
            if name in filenames:
                if name in found:
                    raise ValueError("Urvalt ljud har flera metadatarader.")
                found[name] = {key: row[key] for key in (
                    "Speaker_ID", "pid", "Record_session", "Region_of_Birth",
                    "Region_of_Youth", "station", "type")}
    if set(found) != filenames:
        raise ValueError("Urvalt ljud saknar metadata.")
    return found, {
        "rows": count, "speaker_ids": len(speakers),
        "speaker_ids_with_conflicting_regions": sum(len(v) > 1 for v in speakers.values()),
        "station_speaker_keys": len(station_speakers),
        "station_speaker_keys_with_conflicting_regions": sum(len(v) > 1 for v in station_speakers.values()),
        "consistent_speaker_ids_by_youth_region": dict(Counter(
            next(iter(v))[1] for v in speakers.values() if len(v) == 1))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("remote_prefix", help="Ny unik isolerad projektmapp på Koofr")
    parser.add_argument("--inspect-only", action="store_true",
                        help="Verifiera urval och skriv privat kandidatmanifest utan uppladdning")
    args = parser.parse_args()
    check_disk(args.manifest.parent)
    if args.manifest.exists():
        raise ValueError("Manifestet finns redan; välj en ny körning.")
    clips, transfer = read_prefix()
    metadata, report = inspect_metadata(args.metadata, {PurePosixPath(n).name for n, _, _ in clips})
    manifest = {"source": "NST Swedish ASR 16kHz reorganized, channel 1",
                "rights_reference": "https://www.nb.no/sprakbanken/ressurskatalog/en/oai-nb-no-sbr-56/",
                "license": "CC0-1.0", "metadata_sha256": METADATA_SHA256,
                "audio_url": AUDIO_URL, "audio_etag": AUDIO_ETAG,
                "selection": "first-three-regular-wav-members-in-tar-order-v1",
                "source_transfer": transfer, "metadata_report": report, "objects": []}
    # Ingen uppladdning före kontrollerad format- och metadatamatchning.
    for index, (name, content, summary) in enumerate(clips, 1):
        check_disk(args.manifest.parent)
        destination = args.remote_prefix.rstrip("/") + f"/clip-{index:03}.wav"
        if not args.inspect_only:
            upload_bytes(content, destination)
        manifest["objects"].append({"id": f"nst-poc-{index:03}", "remote": destination,
            "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest(),
            "archive_member": name, "metadata": metadata[PurePosixPath(name).name],
            "local_control": summary, "split": "excluded",
            "exclusion_reason": "transport_poc_only_no_identity_or_label_validation"})
    manifest["uploaded"] = not args.inspect_only
    atomic_json(args.manifest, manifest)
    scale = 1 if sys.platform == "darwin" else 1024
    rss_bound = scale * (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss +
                         resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    print(json.dumps({"uploaded": not args.inspect_only, "clips": len(clips),
                      "audio_bytes": sum(len(c) for _, c, _ in clips),
                      "duration_seconds": sum(s["duration_seconds"] for _, _, s in clips),
                      "rss_upper_bound_bytes": rss_bound, **transfer}, indent=2))
    if rss_bound > 256 * MIB:
        raise RuntimeError("RSS-övre gränsen överstiger pilotmålet 256 MiB.")


if __name__ == "__main__":
    main()
