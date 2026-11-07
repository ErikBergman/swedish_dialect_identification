#!/usr/bin/env python3
"""Hitta granskningsbara uppväxtbelägg i riksdagens anföranden."""

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import date
import hashlib
import html
import io
from pathlib import Path
import re
from time import monotonic
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile

from audit_rixvox import load_places, place_candidates
from training_progress import TrainingProgress
from training_state import fingerprint, read_json, run_lock, write_json


SOURCE = "https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anforanden/"
ATTRIBUTION = "Källa: Sveriges riksdag"
ARCHIVE = re.compile(r"https://data\.riksdagen\.se/dataset/anforande/anforande-([0-9]{4})[0-9]{2,4}\.csvt\.zip")
YEARS = range(1993, 2024)
RUN = Path(__file__).resolve().parents[1] / "runs/rixvox-upbringing-v1"
TAG = re.compile(r"<[^>]+>")
UPBRINGING = re.compile(
    r"\bjag (?:växte (?:själv )?upp|har (?:själv )?vuxit upp|"
    r"föddes och växte upp|är (?:själv )?(?:född och )?uppvuxen)"
    r" (?:i|på) ([^.!?;:]{1,100})",
    re.IGNORECASE,
)
COLUMNS = {"dok_id", "dok_datum", "anforande_nummer", "intressent_id", "anforandetext"}
TEXT_SUFFIX = ["anforandetext", "intressent_id", "rel_dok_id", "replik"]


def download(url, limit):
    with urlopen(url, timeout=60) as response:
        if response.geturl() != url:
            raise ValueError("Oväntad omdirigering för riksdagens öppna data.")
        content = response.read(limit + 1)
    if len(content) > limit:
        raise ValueError("Riksdagens svar överskrider storleksgränsen.")
    return content


def archive_catalogue():
    page = download(SOURCE, 4 * 1024**2).decode("utf-8")
    matches = defaultdict(set)
    for match in ARCHIVE.finditer(page):
        matches[int(match[1])].add(match[0])
    if any(len(matches[year]) != 1 for year in YEARS):
        raise ValueError("Riksdagens katalog saknar ett entydigt CSVT-arkiv för varje valt riksmöte.")
    return {year: matches[year].pop() for year in YEARS}


def summarize_archive(content, places):
    speeches = Counter()
    evidence = []
    with ZipFile(io.BytesIO(content)) as archive:
        members = [item for item in archive.infolist() if not item.is_dir()]
        if len(members) != 1 or members[0].file_size > 128 * 1024**2:
            raise ValueError("CSVT-arkivet har ett oväntat innehåll.")
        with io.TextIOWrapper(archive.open(members[0]), encoding="utf-8-sig", newline="") as source:
            rows = csv.reader(source)
            header = next(rows, [])
            if not COLUMNS <= set(header) or header[-4:] != TEXT_SUFFIX:
                raise ValueError("CSVT-arkivet saknar förväntade kolumner.")
            row_count = recovered = skipped = 0
            for fields in rows:
                row_count += 1
                if len(fields) < len(header):
                    skipped += 1
                    continue
                if len(fields) > len(header):
                    # In older exports, unescaped quotes make the speech text spill into extra fields.
                    # Recover the three trailing columns independently from the transcript.
                    if not fields[-3].isascii() or not fields[-3].isdecimal() or not fields[-1].isalnum():
                        skipped += 1
                        continue
                    fields = fields[:len(header) - 4] + [",".join(fields[len(header) - 4:-3])] + fields[-3:]
                    recovered += 1
                row = dict(zip(header, fields, strict=True))
                speaker = row["intressent_id"].strip()
                document = row["dok_id"].strip().lower()
                speech = row["anforande_nummer"].strip()
                if not speaker.isascii() or not speaker.isdecimal() or not document or not speech.isdecimal():
                    skipped += 1
                    continue
                try:
                    speech_date = date.fromisoformat(row["dok_datum"][:10]).isoformat()
                except ValueError:
                    skipped += 1
                    continue
                speeches[speaker] += 1
                transcript = " ".join(html.unescape(TAG.sub(" ", row["anforandetext"])).split())
                for match in UPBRINGING.finditer(transcript):
                    evidence.append({
                        "riksdagen_id": speaker,
                        "document_id": document,
                        "speech_number": speech,
                        "date": speech_date,
                        "excerpt": transcript[max(0, match.start() - 100):match.end() + 100],
                        "possible_places": place_candidates(match[1], places),
                    })
    return {"rows": row_count, "recovered_rows": recovered, "skipped_rows": skipped,
            "speeches_by_person": dict(speeches), "evidence": evidence}


def audit_year(url, places):
    content = download(url, 32 * 1024**2)
    return {"source_url": url, "source_sha256": hashlib.sha256(content).hexdigest(),
            **summarize_archive(content, places)}


def candidates(parts):
    speeches = Counter()
    evidence = defaultdict(dict)
    for part in parts:
        speeches.update(part["speeches_by_person"])
        for row in part["evidence"]:
            key = row["document_id"], row["speech_number"], row["excerpt"]
            evidence[row["riksdagen_id"]][key] = row

    results = []
    for speaker, rows in sorted(evidence.items()):
        proofs = {key[:2] for key in rows}
        results.append({
            "riksdagen_id": speaker,
            "other_transcript_rows": speeches[speaker] - len(proofs),
            "review_status": "needs_manual_verification",
            "evidence": list(rows.values()),
        })
    return results


def scan(years, places, binding):
    paths = {year: RUN / "years" / f"{year}.json" for year in years}
    parts = {}
    for year, path in paths.items():
        if path.exists():
            part = read_json(path)
            if part["binding"] != binding:
                raise ValueError("Sparad CSVT-metadata hör till en annan granskningsplan.")
            parts[year] = part

    with TrainingProgress(len(years), description="Riksdagstexter", saved=len(parts)) as progress:
        if len(parts) < len(years):
            sources = archive_catalogue()
            started = monotonic()
            with ThreadPoolExecutor(max_workers=3) as workers:
                jobs = {workers.submit(audit_year, sources[year], places): year
                        for year in years if year not in parts}
                errors = {}
                try:
                    for job in as_completed(jobs):
                        year = jobs[job]
                        try:
                            part = job.result()
                        except (OSError, ValueError, BadZipFile, csv.Error) as error:
                            errors[year] = str(error)
                            continue
                        part["binding"] = binding
                        write_json(paths[year], part)
                        parts[year] = part
                        now = monotonic()
                        progress.advance(batch_seconds=now - started)
                        started = now
                finally:
                    for job in jobs:
                        job.cancel()
                if errors:
                    details = ", ".join(f"{year} ({error})" for year, error in sorted(errors.items()))
                    raise RuntimeError(f"Återuppta de saknade riksmötena med samma kommando. Fel i {details}.")
    return {year: parts[year] for year in years}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", action="append", type=int,
                        help="Riksmötets första år, 1993–2023. Kan upprepas. Standard är alla 31.")
    args = parser.parse_args()
    years = sorted(set(args.year or YEARS))
    if any(year not in YEARS for year in years):
        parser.error("Välj riksmöten mellan 1993 och 2023.")
    csv.field_size_limit(4 * 1024**2)
    try:
        with run_lock(RUN):
            places, geo_digest = load_places()
            code_digest = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
            binding = fingerprint([SOURCE, geo_digest, code_digest])
            parts = scan(years, places, binding)
            results = candidates(parts.values())
            report = {
                "attribution": ATTRIBUTION,
                "status": "awaiting_label_review_and_audio_join",
                "years": years,
                "sources": [{"year": year, "url": part["source_url"], "sha256": part["source_sha256"]}
                            for year, part in parts.items()],
                "transcript_rows": sum(part["rows"] for part in parts.values()),
                "recovered_rows": sum(part["recovered_rows"] for part in parts.values()),
                "skipped_rows": sum(part["skipped_rows"] for part in parts.values()),
                "candidate_speakers": len(results),
                "candidates_with_possible_place": sum(any(row["possible_places"] for row in item["evidence"])
                                                      for item in results),
                "other_candidate_transcript_rows": sum(item["other_transcript_rows"] for item in results),
            }
            write_json(RUN / "candidates-private.json", results)
            write_json(RUN / "report.json", report)
            print(f"{report['transcript_rows']:,} anföranderader · {len(results)} talarkandidater · "
                  f"{report['candidates_with_possible_place']} med minst ett förslag på ort.")
            print(f"Rapport: {RUN / 'report.json'}")
    except KeyboardInterrupt:
        parser.exit(130, "Avbrutet. Kör samma kommando igen för att återuppta sparade riksmöten.\n")
    except (OSError, ValueError, KeyError, RuntimeError, BadZipFile, csv.Error) as error:
        parser.exit(1, f"Riksdagstexter: {error}\n")


if __name__ == "__main__":
    main()
