#!/usr/bin/env python3
"""Inventera publikt länkade ljud utan att läsa ljudkroppar eller träna."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from zoneinfo import ZoneInfo

from audit_source_expansion import ALLOWED_LICENSES, MetadataCache, links, normalized, records_from
from prepare_swedia import BASE, CATEGORIES, find_links
from training_state import atomic_write, read_json, run_lock, write_json

ROOT = Path(__file__).resolve().parents[1]
REGIONS = {
    "Bara": ("Skåne", "Gotaland/Skane/", "Bara Svedala Skabersjö Hyby Torup Burlöv Tottarp Genarp Dalby Staffanstorp Lomma Lund Malmö Oxie Klågerup Börringe Arrie Anderslöv Trelleborg Vellinge Skurup Bjuv Löderup"),
    "Fole": ("Gotland", "Gotaland/Gotland/", "Fole Bäl Hejnum Lokrume Bro Visby Väskinde Hejdeby Endre Källunge Vallstena Tingstäde Stenkyrka Martebo Lummelunda Follingbo Barlingbo Boge Othem Slite Gothem Hörsne Dalhem Ekeby Akebäck Hogrän Fårö"),
    "Orsa": ("Dalarna", "Svealand/Dalarna/", "Orsa Mora Våmhus Ore Furudal Skattungbyn Vattnäs Bonäs Färnäs Nusnäs Vinäs Venjan Sollerön Älvdalen Rättvik Boda Leksand Siljansnäs Blyberg Evertsberg Oxberg"),
    "Burträsk": ("Västerbotten", "Norrland/Vasterbotten/", "Burträsk Lövånger Nysätra Ånäset Bygdeå Robertsfors Bureå Skellefteå Norsjö Vindeln Degerfors Bastuträsk Jörn Byske Degerbyn Vebomark Kalvträsk Åmsele"),
}
NEARBY_PHRASES = {"Bara": ("N Rörum", "Norra Rörum", "Västra Ingelstad", "Östra Grevie", "Västra Alstad"),
                  "Burträsk": ("Ånäset (Nysätra)", "Skellefteå landsförsamling", "Skellefteå stadsförsamling")}
AUDIO_BASES = {"Dialektkartan": "https://www4.isof.se/Folkminnen/Svenska_sagor_filer/dialekter/",
               "Folke": "https://sok.folke.isof.se/arkivfiler/publik/"}
SWE_MENU = BASE + "snabbmeny.html"
OUTPUT = ROOT / "runs/nearby-clips-v1"
LICENSE_REFERENCE = "https://researchdata.se/sv/catalogue/dataset/ext0020-1"
ORE_PAGE = "https://oremal.se/inspelningar/"


def safe_request(url, method):
    parts = urlsplit(url)
    if parts.scheme != "https":
        raise ValueError("Endast HTTPS används.")
    if method == "GET" and (url == ORE_PAGE or parts.netloc == "swedia.ling.gu.se" and parts.path.endswith(".html")):
        return
    if method == "HEAD" and parts.path.lower().endswith((".wav", ".mp3", ".m4a", ".ogg", ".flac")):
        if parts.netloc in ("swedia.ling.gu.se", "oremal.se") or any(url.startswith(base) for base in AUDIO_BASES.values()):
            return
    raise ValueError("Adressen eller metoden ingår inte i den läsande inventeringen.")


class SameMethodRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        method = req.get_method()
        safe_request(newurl, method)
        return Request(newurl, method=method, headers={"Accept-Encoding": "identity"})


def open_request(url, method):
    safe_request(url, method)
    return build_opener(SameMethodRedirect()).open(
        Request(url, method=method, headers={"Accept-Encoding": "identity"}), timeout=15)


def html_page(url, directory):
    path = directory / (hashlib.sha256(url.encode()).hexdigest() + ".html")
    if path.exists():
        return path.read_bytes()
    with open_request(url, "GET") as response:
        if response.headers.get_content_type() != "text/html":
            raise ValueError("Förväntade en HTML-sida.")
        body = response.read(256 * 1024 + 1)
    if len(body) > 256 * 1024:
        raise ValueError("HTML-sidan överskrider 256 KiB.")
    atomic_write(path, body)
    time.sleep(0.08)
    return body


def place_key(name):
    return re.sub(r"\s+(sn\.?|socken|stad|s:n)$", "", normalized(name)).strip()


def proximity(anchor, places):
    allow = {place_key(p) for p in REGIONS[anchor][2].split() + list(NEARBY_PHRASES.get(anchor, ()))}
    keys = {place_key(p) for p in places}
    if any(k == place_key(anchor) or k.rstrip("s") == place_key(anchor) for k in keys):
        return "ursprungsort"
    if any(k in allow or k.rstrip("s") in allow for k in keys):
        return "namngivet_närområde"
    return "regional_reserv"


def swedia_catalogue(output):
    directory = output / "cache-swedia"
    # Den äldre publika webbplatsen använder Latin-1.
    menu = html_page(SWE_MENU, directory).decode("latin-1").encode("utf-8")
    records, issues = [], []
    for anchor, (province, prefix, _) in REGIONS.items():
        towns = [(url, label) for url, label in links(menu, SWE_MENU)
                 if url.startswith(BASE + prefix) and url.removeprefix(BASE + prefix).count("/") == 1
                 and url.endswith("/index.html") and normalized(label) != normalized(anchor)]
        for town_url, town in towns:
            try:
                town_links = find_links(html_page(town_url, directory), town_url)
            except (HTTPError, URLError, TimeoutError, ValueError) as exc:
                issues.append({"page": town_url, "issue": str(exc)})
                continue
            for category in CATEGORIES:
                pages = [u for u in town_links if u.startswith(BASE) and urlsplit(u).path.endswith(f"/{category}.html")]
                if len(pages) != 1:
                    issues.append({"page": town_url, "category": category, "issue": "Saknat eller tvetydigt talarval"})
                    continue
                page = pages[0]
                try:
                    urls = find_links(html_page(page, directory), page)
                except (HTTPError, URLError, TimeoutError, ValueError) as exc:
                    issues.append({"page": page, "issue": str(exc)})
                    continue
                # WAV och MP3 på samma talarsida är normalt samma utdrag.
                wav = [u for u in urls if u.startswith(BASE) and u.lower().endswith(".wav")]
                mp3 = [u for u in urls if u.startswith(BASE) and u.lower().endswith(".mp3")]
                if not wav and not mp3:
                    issues.append({"page": page, "issue": "Ingen länkad WAV eller MP3"})
                for url in wav or mp3:
                    records.append({"area": anchor, "province": province, "places": [town],
                        "scope": proximity(anchor, [town]), "source": "SweDia", "page": page,
                        "audio_url": url, "alternate_audio_urls": mp3 if wav else [],
                        "speaker_category": category, "rights": "forskning_undervisning",
                        "rights_reference": LICENSE_REFERENCE, "place_basis": "lokalt_dialektprov",
                        "speaker_upbringing_verified": False})
        print(f"SweDia {anchor}: {len(towns)} orter, {sum(r['area'] == anchor for r in records)} ljudlänkar.", flush=True)
    return records, issues


class AudioElements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = set()

    def handle_starttag(self, tag, attrs):
        src = dict(attrs).get("src")
        if tag in ("audio", "source") and src:
            url = urljoin(ORE_PAGE, src)
            if urlsplit(url).netloc == "oremal.se" and urlsplit(url).path.lower().endswith((".mp3", ".wav", ".m4a", ".ogg")):
                self.urls.add(url)


def ore_catalogue(output):
    parser = AudioElements()
    parser.feed(html_page(ORE_PAGE, output / "cache-ore").decode("utf-8", errors="replace"))
    return [{"area": "Orsa", "province": "Dalarna", "places": ["Ore socken"], "scope": "namngivet_närområde",
             "source": "Oremål", "page": ORE_PAGE, "audio_url": url, "rights": "ej_klarlagd",
             "rights_reference": "https://oremal.se/", "place_basis": "källans_oremålsinspelning",
             "speaker_upbringing_verified": False} for url in sorted(parser.urls)]


def isof_pages(cache, province, source):
    size, offset, total, seen = (8 if source == "Dialektkartan" else 40), 0, None, set()
    while total is None or offset < total:
        params = {"type": "inspelning" if source == "Dialektkartan" else "arkiv", "place": province,
                  "size": size, "from": offset, "add_aggregations": "false"}
        if source == "Folke":
            params.update(categorytypes="tradark", publishstatus="published", has_media="true",
                          recordtype="one_accession_row")
        url = "https://ull.isof.se/folkeservice/api/es/documents/?" + urlencode(params)
        try:
            payload = json.loads(cache.get(url))
        except ValueError as exc:
            if "Metadatasvaret överskrider" in str(exc) and size > 1:
                size = max(1, size // 2)
                continue
            raise
        count = payload.get("metadata", {}).get("total", {})
        if count.get("relation") != "eq" or not 0 <= count.get("value", -1) <= 2000:
            raise ValueError("Oväntad katalogstorlek; högst 2 000 poster per källa och landskap.")
        if total is not None and total != count["value"]:
            raise ValueError("Katalogens träffantal ändrades under pagineringen.")
        total = count["value"]
        records = records_from(payload)
        if not records and offset < total:
            raise ValueError("Tom katalogsida trots kvarvarande träffar.")
        for record in records:
            key = str(record["id"])
            if key in seen:
                raise ValueError("Upprepade katalogposter vid paginering.")
            seen.add(key)
        offset += len(records)
        yield records, total, offset
        if offset >= total:
            break


def isof_record(record, anchor, province, source):
    places = [p for p in record.get("places", []) if normalized(p.get("landskap") or "") == normalized(province)]
    names = list(dict.fromkeys(p["name"] for p in places if p.get("name")))
    if not names:
        return []
    ids = sorted({str(p["id"]) for p in record.get("persons", []) if p.get("relation") == "informant" and p.get("id")})
    post = str(record["id"])
    page = ("https://dialektkartan.isof.se/#/records/" if source == "Dialektkartan" else
            "https://sok.folke.isof.se/records/") + quote(post, safe="")
    license_url = record.get("copyrightlicense") or None
    result = []
    for medium in record.get("media", []):
        audio = medium.get("source") or ""
        if medium.get("type") != "audio" or not audio or urlsplit(audio).scheme or audio.startswith("/"):
            continue
        path = unquote(audio)
        if any(part in ("", ".", "..") for part in path.split("/")) or "\\" in path:
            continue
        audio_url = AUDIO_BASES[source] + quote(path, safe="/")
        result.append({"area": anchor, "province": province, "places": names, "scope": proximity(anchor, names),
            "source": source, "record_id": post, "page": page, "audio_url": audio_url,
            "year": record.get("year"), "place_basis": sorted({p.get("type") or "okänd" for p in places}),
            "rights": "uttrycklig_cc_postlicens" if license_url in ALLOWED_LICENSES else "ej_klarlagd",
            "rights_reference": license_url, "informant_ids": ids, "speaker_upbringing_verified": False})
    return result


def isof_catalogue(output):
    cache = MetadataCache(output / "cache-isof", max_bytes=384 * 1024**2, max_requests=600)
    all_rows, stats = [], []
    for source in AUDIO_BASES:
        for anchor, (province, _, _) in REGIONS.items():
            rows, offset, total, error = [], 0, None, None
            try:
                for records, total, offset in isof_pages(cache, province, source):
                    for record in records:
                        rows.extend(isof_record(record, anchor, province, source))
                    if offset == total or offset % 200 == 0:
                        print(f"{source} {province}: {offset}/{total} poster, {len(rows)} ljudlänkar.", flush=True)
            except (HTTPError, URLError, TimeoutError, ValueError, RuntimeError) as exc:
                error = str(exc)
                print(f"{source} {province}: ofullständig kataloggranskning ({offset}/{total}): {error}", flush=True)
            all_rows.extend(rows)
            stats.append({"source": source, "area": anchor, "province": province, "records_scanned": offset,
                          "query_total": total, "complete": error is None and offset == total, "error": error})
            write_json(output / "isof-progress-private.json", {"rows": all_rows, "queries": stats})
    return all_rows, stats


def deduplicate(rows):
    unique = {}
    for row in rows:
        key = row["audio_url"]
        if key not in unique:
            unique[key] = {**row, "references": []}
        candidate = unique[key]
        reference = {k: row[k] for k in ("area", "places", "page", "rights", "rights_reference")}
        if reference not in candidate["references"]:
            candidate["references"].append(reference)
        if row["area"] == candidate["area"]:
            candidate["places"] = sorted(set(candidate["places"]) | set(row["places"]))
            candidate["scope"] = proximity(row["area"], candidate["places"])
        # Behåll osäkert licensläge vid olika uppgifter om exakt samma länk.
        if row["rights_reference"] != candidate["rights_reference"]:
            candidate["rights"], candidate["rights_reference"] = "motstridiga_eller_ofullständiga_postuppgifter", None
    return list(unique.values())


def head_audio(url):
    try:
        with open_request(url, "HEAD") as response:
            kind = response.headers.get_content_type()
            length = response.headers.get("Content-Length")
            return {"http_status": response.status, "content_type": kind, "bytes": int(length) if length and length.isdigit() else None,
                    "verified_header": response.status == 200 and length != "0" and (kind.startswith("audio/") or kind in ("application/octet-stream", "application/ogg")),
                    "final_url": response.url}
    except (HTTPError, URLError, TimeoutError, ValueError) as exc:
        return {"http_status": exc.code if isinstance(exc, HTTPError) else None, "verified_header": False, "issue": str(exc)}


def verify_headers(rows, output, limit):
    path = output / "heads-private.json"
    saved = read_json(path) if path.exists() else {}
    priority = {"ursprungsort": 0, "namngivet_närområde": 1, "regional_reserv": 2}
    pending = [r for r in rows if r["audio_url"] not in saved]
    pending.sort(key=lambda r: (r["source"] != "SweDia", priority[r["scope"]], r["rights"] != "uttrycklig_cc_postlicens", r["area"], r["audio_url"]))
    # Balansera HEAD-kontrollen mellan de fyra områdena inom varje prioritet.
    buckets = [[r for r in pending if r["area"] == area] for area in REGIONS]
    chosen = [bucket[n] for n in range(max(map(len, buckets), default=0)) for bucket in buckets if n < len(bucket)][:limit]
    with ThreadPoolExecutor(max_workers=4) as workers:
        for n, (row, result) in enumerate(zip(chosen, workers.map(head_audio, [r["audio_url"] for r in chosen])), 1):
            saved[row["audio_url"]] = result
            write_json(path, saved)
            if n % 40 == 0 or n == len(chosen):
                print(f"Ljudrubriker kontrollerade: {n}/{len(chosen)}; inga ljudbyte lästa.", flush=True)
    return saved


def write_catalogue(rows, output, queries, issues, headers):
    for row in rows:
        row["head"] = headers.get(row["audio_url"])
    rows.sort(key=lambda r: (r["area"], r["scope"] == "regional_reserv", r["source"], r["places"], r["audio_url"]))
    write_json(output / "candidate-clips-private.json", rows)
    summary = {"as_of": datetime.now(ZoneInfo("Europe/Stockholm")).isoformat(),
               "total_audio_links": len(rows), "head_verified_links": sum(bool(r["head"] and r["head"]["verified_header"]) for r in rows),
               "audio_bytes_read": 0, "queries": queries, "swedia_issues": issues, "areas": {}}
    index = ["# Ljudlänkar kring pilotorterna", "", f"{len(rows)} olika ljudadresser. Inga ljudfiler hämtade.", "",
             "| Lista | Namngivet närområde | Ursprungsort | Regional reserv | HEAD bekräftad i närområde/ursprungsort |",
             "|---|---:|---:|---:|---:|"]
    for area in REGIONS:
        subset = [r for r in rows if r["area"] == area]
        summary["areas"][area] = {"links": len(subset), "sources": dict(Counter(r["source"] for r in subset)),
            "scope": dict(Counter(r["scope"] for r in subset)), "cc_post_links": sum(r["rights"] == "uttrycklig_cc_postlicens" for r in subset),
            "head_verified": sum(bool(r["head"] and r["head"]["verified_header"]) for r in subset),
            "nearby_places": sorted({p for r in subset if r["scope"] != "regional_reserv" for p in r["places"]
                                     if proximity(area, [p]) != "regional_reserv"})}
        counts = summary["areas"][area]["scope"]
        near = [r for r in subset if r["scope"] != "regional_reserv"]
        good = sum(bool(r["head"] and r["head"]["verified_header"]) for r in near)
        index.append(f"| [{area}]({area}.md) | {counts.get('namngivet_närområde', 0)} | {counts.get('ursprungsort', 0)} | {counts.get('regional_reserv', 0)} | {good}/{len(near)} |")
        lines = [f"# Ljudkandidater kring {area}", "", "Kataloglänkar, inte en godkänd träningsmängd. HEAD läser bara serverns svarsrubrik.", ""]
        for scope, title in (("ursprungsort", "Ursprungsorten"), ("namngivet_närområde", "Namngivet närområde"), ("regional_reserv", "Regional reserv")):
            items = [r for r in subset if r["scope"] == scope]
            lines.extend((f"## {title} ({len(items)} länkar)", "", "| Ort i källan | Källa | År | Länkar | Villkor i källan | HEAD |", "|---|---|---|---|---|---|"))
            for r in items:
                state = "ej testad" if r["head"] is None else "ljudtyp/200" if r["head"]["verified_header"] else str(r["head"].get("http_status") or "ej verifierad")
                places = ", ".join(r["places"]).replace("|", "\\|")
                rights = r["rights"].replace("_", " ")
                lines.append(f"| {places} | {r['source']} | {r.get('year') or '–'} | [Post](<{r['page']}>), [ljud](<{r['audio_url']}>) | {rights} | {state} |")
            lines.append("")
        atomic_write(output / f"{area}.md", "\n".join(lines).encode())
    write_json(output / "summary.json", summary)
    index += ["", "Varje områdeslista har länkar till källpost och ljud. Närliggande orter listas före regional reserv.",
              "Olika adresser kan avse samma inspelning. HEAD gäller bara serverns svarsrubrik. Inga klipp är valda för träning.", ""]
    atomic_write(output / "index.md", "\n".join(index).encode())
    print(json.dumps({k: summary[k] for k in ("total_audio_links", "head_verified_links", "areas")}, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head-limit", type=int, default=240, help="Högst detta antal nya HEAD-anrop per start")
    parser.add_argument("--head-only", action="store_true", help="Använd redan sparad katalog och kontrollera fler ljudrubriker")
    parser.add_argument("--nearby-only", action="store_true", help="Kontrollera endast rubriker för närområdet och ursprungsorten")
    args = parser.parse_args()
    if not 0 <= args.head_limit <= 500:
        parser.error("HEAD-gränsen måste ligga mellan 0 och 500.")
    with run_lock(OUTPUT):
        if args.head_only:
            rows = read_json(OUTPUT / "candidate-clips-private.json")
            old = read_json(OUTPUT / "summary.json")
            queries, issues = old["queries"], old["swedia_issues"]
        else:
            swedia, issues = swedia_catalogue(OUTPUT)
            write_json(OUTPUT / "swedia-private.json", swedia)
            try:
                ore = ore_catalogue(OUTPUT)
                print(f"Oremål: {len(ore)} ljudlänkar från inspelningssidan.", flush=True)
            except (HTTPError, URLError, TimeoutError, ValueError) as exc:
                ore = []
                issues.append({"page": ORE_PAGE, "issue": str(exc)})
            isof, queries = isof_catalogue(OUTPUT)
            rows = deduplicate(swedia + isof + ore)
        for row in rows:
            row["scope"] = proximity(row["area"], row["places"])
        # Gör katalogen användbar även om HEAD-kontrollen avbryts.
        heads = OUTPUT / "heads-private.json"
        write_catalogue(rows, OUTPUT, queries, issues, read_json(heads) if heads.exists() else {})
        if args.head_limit:
            selected = [r for r in rows if r["scope"] != "regional_reserv"] if args.nearby_only else rows
            write_catalogue(rows, OUTPUT, queries, issues, verify_headers(selected, OUTPUT, args.head_limit))


if __name__ == "__main__":
    main()
