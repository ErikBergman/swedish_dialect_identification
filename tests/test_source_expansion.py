import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import audit_source_expansion as audit


class Response(io.BytesIO):
    status = 200
    url = "https://ull.isof.se/folkeservice/api/es/documents/"


class ExpansionTests(unittest.TestCase):
    def test_audio_and_foreign_hosts_rejected_before_request(self):
        for url in ["https://example.com/metadata", audit.ARCHIVE + "/flat/islandora/object/lat:test/datastream/OBJ/download",
                    "http://ull.isof.se/folkeservice/api/es/documents/"]:
            with self.assertRaises(ValueError):
                audit.validate_metadata_url(url)

    def test_cached_page_survives_restart_without_network(self):
        url = "https://ull.isof.se/folkeservice/api/es/documents/?size=1"
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(audit, "open_metadata", return_value=Response(b'{}')):
                audit.MetadataCache(directory).get(url)
            with patch.object(audit, "open_metadata") as request:
                self.assertEqual(audit.MetadataCache(directory).get(url), b'{}')
                request.assert_not_called()

    def test_forbidden_is_not_retried(self):
        url = audit.COLLECTION
        error = urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        with tempfile.TemporaryDirectory() as directory, patch.object(
                audit, "open_metadata", side_effect=error) as request:
            with self.assertRaises(urllib.error.HTTPError):
                audit.MetadataCache(directory).get(url)
            self.assertEqual(request.call_count, 1)

    def test_byte_budget_rejects_before_cache_commit(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(
                audit, "open_metadata", return_value=Response(b'12345')):
            cache = audit.MetadataCache(directory, max_bytes=4)
            with self.assertRaises(ValueError):
                cache.get("https://ull.isof.se/folkeservice/api/es/documents/")
            self.assertEqual(cache.index, {})

    def test_redirect_to_audio_is_rejected_before_following(self):
        request = audit.urllib.request.Request(audit.COLLECTION)
        with self.assertRaises(ValueError):
            audit.MetadataRedirectHandler().redirect_request(
                request, None, 302, "Found", {},
                audit.COLLECTION + "/datastream/OBJ/download")

    def test_only_consultant_codes_count_and_repeats_are_deduplicated(self):
        body = b'''<strong>Role</strong> : <span>Collector</span>
<strong>Code</strong> : <span>staff</span>
<strong>Role</strong> : <span>Consultant</span>
<strong>Code</strong> : <span>town_ym_1</span>
<strong>Role</strong> : <span>Consultant</span>
<strong>Code</strong> : <span>town_ym_1</span>'''
        self.assertEqual(audit.consultant_codes(body), {"town_ym_1"})

    def test_collection_pagination_deduplicates_session_urls(self):
        base = audit.ARCHIVE + "/flat/islandora/object/lat:collection"
        session = "/flat/islandora/object/lat:session"
        first = f'<a href="{session}" title="town_ym_1">sample</a><a href="?page=1">next</a>'.encode()
        second = f'<a href="{session}" title="town_ym_1">sample</a>'.encode()

        class Cache:
            def get(self, url):
                return second if "page=1" in url else first

        self.assertEqual(len(audit.collection_entries(Cache(), base)), 1)

    def test_aggregate_summary_contains_counts_not_person_ids(self):
        report = audit.summary({}, {"Town": {"single_informant_licensed_ids": ["private-1", "private-2"],
                                              "geography_verified_for_training": False}})
        self.assertEqual(report["isof"]["Town"]["single_informant_licensed_ids"], 2)
        self.assertNotIn("private-", json.dumps(report))
        self.assertFalse(report["new_training_audio_imported"])
        self.assertFalse(report["isof"]["Town"]["geography_verified_for_training"])


if __name__ == "__main__":
    unittest.main()
