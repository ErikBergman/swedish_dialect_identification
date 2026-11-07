from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_geography import place_key, postal_key, prefix_rows


class GeographyTests(unittest.TestCase):
    def test_normalizes_swedish_places_and_full_postcodes(self):
        self.assertEqual(place_key("  Burtra\u0308sk "), "burträsk")
        self.assertNotEqual(place_key("Orsa"), place_key("Örsa"))
        self.assertEqual(postal_key("se-621 75"), "62175")
        with self.assertRaises(ValueError):
            postal_key("621")

    def test_prefix_uses_distinct_points_and_ignores_uncertain_postcodes(self):
        postcodes = [
            {"key": key, "latitude": latitude, "longitude": 18.0, "source_accuracy": accuracy}
            for key, latitude, accuracy in (
                ("62101", 57.0, 4), ("62102", 57.0, 4), ("62103", 58.0, 6),
                ("62104", 60.0, 1), ("62105", 60.0, None),
                ("62106", 60.0, 4), ("62106", 61.0, 4),
                ("62201", 57.5, 4), ("62301", 57.5, 1),
            )
        ]
        rows = {row["key"]: row for row in prefix_rows(postcodes)}
        self.assertEqual(set(rows), {"621", "622"})
        self.assertEqual(rows["621"]["latitude"], 57.5)
        self.assertEqual(rows["621"]["supporting_postcodes"], 3)
        self.assertEqual(rows["621"]["distinct_points"], 2)
        self.assertAlmostEqual(rows["621"]["source_spread_km"], 55.6, places=1)
        self.assertIsNone(rows["622"]["source_spread_km"])
