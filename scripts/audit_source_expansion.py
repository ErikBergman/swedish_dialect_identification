#!/usr/bin/env python3
"""Granska fler källtalare per pilotort utan att hämta eller flytta ljud."""

import argparse
from datetime import datetime
import hashlib
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

from training_state import atomic_write, read_json, run_lock, write_json

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "https://archive.humlab.lu.se"
COLLECTION = ARCHIVE + "/flat/islandora/object/lat:10050_00_0000_0000_0000_0FF8_E"
TOWNS = {"Bara": ("Götaland", "Skåne"), "Fole": ("Götaland", "Gotland"),
         "Orsa": ("Svealand", "Dalarna"), "Burträsk": ("Norrland", "Västerbotten")}
PAGE_SIZE = 10
MAX_RECORDS = 150
ALLOWED_LICENSES = {"https://creativecommons.org/licenses/by/2.5/se/",
                    "https://creativecommons.org/licenses/by/4.0/",
                    "https://creativecommons.org/publicdomain/zero/1.0/"}


def canonical_url(url):
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc,
        parts.path.replace("%3A", ":").replace("%3a", ":"), parts.query, ""))


def normalized(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def validate_metadata_url(url):
    parts = urllib.parse.urlsplit(url)
    allowed = ((parts.netloc == "archive.humlab.lu.se" and
                parts.path.startswith("/flat/islandora/object/") and "/datastream/" not in parts.path) or
               (parts.netloc == "ull.isof.se" and
                (parts.path == "/folkeservice/api/es/documents/" or
                 parts.path.startswith("/folkeservice/api/persons/"))))
    if parts.scheme != "https" or not allowed:
        raise ValueError("Endast granskade publika metadataadresser tillåts; inga ljud-/datastream-anrop.")


class MetadataRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        validate_metadata_url(new_url)
        return super().redirect_request(request, fp, code, message, headers, new_url)


def open_metadata(request, *, timeout):
    return urllib.request.build_opener(MetadataRedirectHandler()).open(request, timeout=timeout)


class MetadataCache:
    def __init__(self, directory, *, max_bytes=32 * 1024**2, max_requests=200):
        self.directory = Path(directory)
        self.path = self.directory / "index.json"
        self.directory.mkdir(parents=True, exist_ok=True)
        self.index = read_json(self.path) if self.path.exists() else {}
        self.max_bytes, self.max_requests, self.requests = max_bytes, max_requests, 0

    def get(self, url):
        url = canonical_url(url)
        validate_metadata_url(url)
        key = hashlib.sha256(url.encode()).hexdigest()
        path = self.directory / (key + ".body")
        if key in self.index:
            body = path.read_bytes()
            if hashlib.sha256(body).hexdigest() != self.index[key]["sha256"]:
                raise ValueError("Metadatacachen är skadad; ingen tyst omhämtning görs.")
            return body
        if self.requests >= self.max_requests:
            raise RuntimeError("Anropsbudgeten är nådd. Sparade sidor återanvänds vid nästa start.")
        used = sum(item["bytes"] for item in self.index.values())
        limit = min(4 * 1024**2, self.max_bytes - used)
        if limit <= 0:
            raise RuntimeError("Metadatabudgeten på 32 MiB är nådd.")
        for attempt in range(3):
            self.requests += 1
            if self.requests > self.max_requests:
                raise RuntimeError("Anropsbudgeten är nådd.")
            try:
                request = urllib.request.Request(url, headers={"Accept-Encoding": "identity"})
                with open_metadata(request, timeout=20) as response:
                    validate_metadata_url(response.url)
                    if response.status != 200:
                        raise ValueError("Oväntad metadatarespons.")
                    body = response.read(limit + 1)
                    if len(body) > limit:
                        raise ValueError("Metadatasvaret överskrider bytebudgeten.")
                break
            except urllib.error.HTTPError as exc:
                if exc.code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                    raise
            except (OSError, urllib.error.URLError):
                if attempt == 2:
                    raise
            time.sleep(2**attempt)
        atomic_write(path, body)
        self.index[key] = {"url": url, "sha256": hashlib.sha256(body).hexdigest(),
                           "bytes": len(body), "observed_at": datetime.now(ZoneInfo("Europe/Stockholm")).isoformat()}
        write_json(self.path, self.index)
        time.sleep(0.1)
        return body


class AnchorParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.current, self.text, self.links = None, [], []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "a":
            self.current, self.text = values, []

    def handle_data(self, data):
        if self.current is not None:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.current is not None:
            if self.current.get("href"):
                self.links.append((self.current["href"], self.current.get("title") or " ".join(self.text)))
            self.current = None


def links(body, url):
    parser = AnchorParser()
    parser.feed(body.decode("utf-8", errors="replace"))
    return list(dict.fromkeys((canonical_url(urllib.parse.urljoin(url, href)), label.strip())
                              for href, label in parser.links))


def child(cache, parent, title):
    matches = {url for url, label in links(cache.get(parent), parent)
               if normalized(label) == normalized(title) and "/islandora/object/" in url}
    if len(matches) != 1:
        raise ValueError(f"Saknad eller tvetydig samlingslänk för {title}.")
    return matches.pop()


def collection_entries(cache, url):
    pending, visited, entries = [url], set(), {}
    base_path = urllib.parse.urlsplit(url).path
    while pending:
        page = pending.pop(0)
        if page in visited:
            continue
        if len(visited) >= 5:
            raise ValueError("Samlingslistan överskrider fem sidor.")
        visited.add(page)
        for target, label in links(cache.get(page), page):
            parts = urllib.parse.urlsplit(target)
            if parts.netloc != "archive.humlab.lu.se" or "/islandora/object/" not in parts.path:
                continue
            if parts.path == base_path and re.fullmatch(r"page=\d+", parts.query):
                pending.append(target)
            elif label and parts.path != base_path and not parts.query and re.search(
                    r"_(?:om|ow|ym|yw)_\d+", label, flags=re.I):
                entries[target] = label
    return entries


def consultant_codes(body):
    text = body.decode("utf-8", errors="replace")
    codes = set()
    for match in re.finditer(r"<strong>Role</strong>\s*:\s*<span>Consultant</span>", text):
        remaining = text[match.end():]
        remaining = re.split(r"<strong>Role</strong>|<strong>Resources</strong>", remaining, maxsplit=1)[0]
        code = re.search(r"<strong>Code</strong>\s*:\s*<span>([^<]+)</span>", remaining)
        if code and code.group(1).strip():
            codes.add(unescape(code.group(1).strip()).casefold())
    return codes


def audit_swedia(cache, output):
    result = {}
    for town, ancestors in TOWNS.items():
        try:
            url = COLLECTION
            for name in (*ancestors, town):
                url = child(cache, url, name)
            sections = {}
            for section in ("Public", "Spontaneous"):
                section_url = child(cache, url, section)
                entries = collection_entries(cache, section_url)
                codes, missing = set(), 0
                for session_url in entries:
                    found = consultant_codes(cache.get(session_url))
                    codes.update(found)
                    missing += not bool(found)
                sections[section] = {"collection_url": section_url, "sessions": len(entries),
                                     "consultant_codes": sorted(codes), "sessions_without_code": missing}
            public = set(sections["Public"]["consultant_codes"])
            full = set(sections["Spontaneous"]["consultant_codes"])
            result[town] = {"sections": sections, "new_codes_outside_public": sorted(full - public),
                            "public_codes_missing_from_spontaneous": sorted(public - full),
                            "audio_access": "not_retested_previous_403_owner_permission_needed"}
            write_json(output / "swedia-private.json", result)
            print(f"SweDia {town}: {len(public)} publika koder, {len(full)} spontantal-koder, {len(full-public)} ytterligare.", flush=True)
        except (ValueError, urllib.error.HTTPError) as exc:
            result[town] = {"error": str(exc), "complete": False}
            write_json(output / "swedia-private.json", result)
    return result


def records_from(payload):
    return [item.get("_source", item) for item in payload.get("data", [])]


def audit_isof(cache, output):
    result = {}
    for town in TOWNS:
        records, seen, expected_total = [], set(), None
        for offset in range(0, MAX_RECORDS, PAGE_SIZE):
            params = {"type": "arkiv", "categorytypes": "tradark", "publishstatus": "published",
                      "has_media": "true", "add_aggregations": "false", "recordtype": "one_accession_row",
                      "place": town, "size": PAGE_SIZE, "from": offset}
            url = "https://ull.isof.se/folkeservice/api/es/documents/?" + urllib.parse.urlencode(params)
            payload = json.loads(cache.get(url))
            total = payload.get("metadata", {}).get("total")
            if isinstance(total, dict) and total.get("relation") == "eq":
                expected_total = total["value"]
            page = records_from(payload)
            for record in page:
                if str(record["id"]) in seen:
                    raise ValueError("Upprepade Isof-poster mellan sidor; pagineringen måste granskas.")
                seen.add(str(record["id"]))
                records.append(record)
            if len(page) < PAGE_SIZE or expected_total is not None and len(records) >= expected_total:
                break
        informants = {str(p["id"]): p for record in records for p in record.get("persons", [])
                      if p.get("relation") == "informant"}
        profiles = {}
        for person_id in informants:
            url = "https://ull.isof.se/folkeservice/api/persons/" + urllib.parse.quote(person_id, safe="") + "/"
            profiles[person_id] = json.loads(cache.get(url))
        audio_records = [r for r in records if any(m.get("type") == "audio" and m.get("source") for m in r.get("media", []))]
        licensed = [r for r in audio_records if r.get("copyrightlicense") in ALLOWED_LICENSES]
        candidate_ids = set()
        for record in licensed:
            people = {str(p["id"]) for p in record.get("persons", []) if p.get("relation") == "informant"}
            if len(people) == 1:
                candidate_ids.update(people)
        # Förekomst av biografi/födelseort är ett granskningsspår, aldrig automatisk uppväxtetikett.
        with_geography = {key for key, p in profiles.items() if p.get("birthplace") or p.get("places")}
        with_biography = {key for key, p in profiles.items() if p.get("biography")}
        sources = {m["source"] for r in audio_records for m in r["media"] if m.get("type") == "audio" and m.get("source")}
        row = {"query_total": expected_total, "records_scanned": len(records),
               "complete_query": expected_total is not None and len(records) == expected_total,
               "audio_records": len(audio_records), "distinct_audio_sources": len(sources),
               "licensed_audio_records": len(licensed), "distinct_informant_ids": len(informants),
               "single_informant_licensed_ids": sorted(candidate_ids),
               "profile_geography_ids": sorted(with_geography), "profile_biography_ids": sorted(with_biography),
               "candidate_ids_with_geography": sorted(candidate_ids & with_geography),
               "candidate_ids_with_biography": sorted(candidate_ids & with_biography),
               "geography_verified_for_training": False,
               "place_filter_semantics": "source_search_match_not_verified_upbringing"}
        result[town] = row
        write_json(output / "isof-private.json", result)
        print(f"Isof {town}: {len(records)} poster, {len(informants)} informant-ID:n, {len(licensed)} licensmärkta ljudposter, {len(candidate_ids & with_geography)} kandidat-ID:n med geografifält.", flush=True)
    return result


def summary(swedia, isof):
    return {"audit_version": "source-expansion-v1",
            "generated_at": datetime.now(ZoneInfo("Europe/Stockholm")).isoformat(),
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "swedia": {town: (
                {"complete": False, "error": row["error"]} if "error" in row else {
                 "public_codes": len(row["sections"]["Public"]["consultant_codes"]),
                 "spontaneous_codes": len(row["sections"]["Spontaneous"]["consultant_codes"]),
                 "additional_codes": len(row["new_codes_outside_public"]),
                 "unmatched_public_codes": len(row["public_codes_missing_from_spontaneous"]),
                 "sessions_without_code": sum(s["sessions_without_code"] for s in row["sections"].values()),
                 "audio_access": row["audio_access"]}) for town, row in swedia.items()},
            "isof": {town: {key: len(value) if isinstance(value, list) else value
                              for key, value in row.items()} for town, row in isof.items()},
            "new_training_audio_imported": False,
            "next_training_requires": ["rights_and_access", "speaker_identity_review", "locality_review",
                                       "new_predeclared_evaluation"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "runs" / "source-expansion-v1")
    args = parser.parse_args()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / "runs"):
        parser.error("Privata metadata ska ligga under Git-ignorerade runs/.")
    with run_lock(output):
        cache = MetadataCache(output / "cache")
        swedia = audit_swedia(cache, output)
        isof = audit_isof(cache, output)
        report = summary(swedia, isof)
        report["cache"] = {"pages": len(cache.index),
                           "response_bytes": sum(row["bytes"] for row in cache.index.values()),
                           "new_http_attempts": cache.requests,
                           "max_response_bytes": cache.max_bytes,
                           "max_http_attempts_per_start": cache.max_requests}
        write_json(output / "summary.json", report)
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
