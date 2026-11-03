from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.request import Request

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
import find_nearby_clips as clips


class NearbyClipsTests(unittest.TestCase):
    def test_head_redirect_stays_head_and_audio_get_is_rejected(self):
        a = clips.BASE + "a.wav"
        b = clips.BASE + "b.wav"
        redirect = clips.SameMethodRedirect()
        self.assertEqual(redirect.redirect_request(Request(a, method="HEAD"), None, 302, "", {}, b).get_method(), "HEAD")
        with self.assertRaises(ValueError):
            clips.safe_request(a, "GET")
        with self.assertRaises(ValueError):
            redirect.redirect_request(Request(a, method="HEAD"), None, 302, "", {}, "https://example.com/b.wav")

    def test_swedias_two_encodings_count_as_one_candidate(self):
        town = clips.BASE + "Gotaland/Skane/Loderup/index.html"
        page = town.replace("index.html", "om.html")
        pages = {clips.SWE_MENU: f'<a href="{town}">Löderup</a>'.encode("latin-1"),
                 town: b'<a href="om.html">A</a>', page: b'<a href="voice.wav">WAV</a><a href="voice.mp3">MP3</a>'}
        with tempfile.TemporaryDirectory() as tmp, patch.object(clips, "html_page", side_effect=lambda url, _: pages[url]):
            rows, _ = clips.swedia_catalogue(Path(tmp))
        self.assertEqual(len(rows), 1)
        self.assertTrue(rows[0]["audio_url"].endswith(".wav"))
        self.assertEqual(len(rows[0]["alternate_audio_urls"]), 1)
        self.assertEqual(rows[0]["places"], ["Löderup"])

    def test_archive_geography_stays_separate_and_only_audio_is_counted(self):
        row = {"id": "demo", "places": [{"landskap": "Västerbotten", "name": "Lövångers sn", "type": "place_collected"},
                                       {"landskap": "Skåne", "name": "Lund sn", "type": "place_collected"}],
               "media": [{"type": "image", "source": "photo.jpg"}, {"type": "audio", "source": "Ljud/Prov 1.mp3"},
                         {"type": "audio", "source": "../private.mp3"}]}
        entries = clips.isof_record(row, "Burträsk", "Västerbotten", "Folke")
        self.assertEqual(len(entries), 1)
        self.assertTrue(entries[0]["audio_url"].endswith("/Ljud/Prov%201.mp3"))
        self.assertEqual(entries[0]["places"], ["Lövångers sn"])
        self.assertEqual(entries[0]["scope"], "namngivet_närområde")
        self.assertFalse(entries[0]["speaker_upbringing_verified"])

    def test_same_audio_url_has_one_candidate_and_license_conflict_is_retained(self):
        row = {"area": "Bara", "places": ["Dalby sn"], "page": "https://example.com/1", "audio_url": "https://example.com/audio.mp3",
               "rights": "ej_klarlagd", "rights_reference": None}
        same = {**row, "page": "https://example.com/2", "rights": "uttrycklig_cc_postlicens",
                "rights_reference": "https://creativecommons.org/licenses/by/2.5/se/"}
        result = clips.deduplicate([row, same])
        self.assertEqual(len(result), 1)
        self.assertEqual(len(result[0]["references"]), 2)
        self.assertEqual(result[0]["rights"], "motstridiga_eller_ofullständiga_postuppgifter")

    def test_local_and_wider_reserve_are_distinct(self):
        self.assertEqual(clips.proximity("Bara", ["N Rörum"]), "namngivet_närområde")
        self.assertEqual(clips.proximity("Burträsk", ["Ånäset (Nysätra)"]), "namngivet_närområde")
        self.assertEqual(clips.proximity("Orsa", ["Särna sn"]), "regional_reserv")
        self.assertEqual(clips.proximity("Orsa", ["Orsa sn"]), "ursprungsort")
        self.assertEqual(clips.proximity("Burträsk", ["Burträsks sn"]), "ursprungsort")


if __name__ == "__main__":
    unittest.main()
