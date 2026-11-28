from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from live_dialect import WINDOW_SECONDS, suppress_background_noise, window_features


class NoiseSuppressionTests(unittest.TestCase):
    rate = 16000

    def test_suppression_keeps_a_stronger_signal_and_reduces_background_noise(self):
        seconds = np.arange(self.rate * WINDOW_SECONDS) / self.rate
        noise = np.random.default_rng(0).normal(0, 0.01, seconds.shape).astype(np.float32)
        active = (seconds >= 3) & (seconds < 7)
        tone = (0.1 * np.sin(2 * np.pi * 440 * seconds) * active).astype(np.float32)
        samples = tone + noise

        filtered = suppress_background_noise(samples, self.rate)

        self.assertEqual(filtered.shape, samples.shape)
        quiet = seconds < 2
        self.assertLess(np.std(filtered[quiet]), 0.9 * np.std(noise[quiet]))
        self.assertGreater(np.dot(filtered, tone), 0.95 * np.dot(tone, tone))

    def test_suppression_applies_before_the_low_signal_check(self):
        size = self.rate * WINDOW_SECONDS
        noise = np.random.default_rng(0).normal(0, 0.0064, size).astype(np.float32)

        self.assertIsNotNone(window_features(noise, self.rate))
        self.assertIsNone(window_features(noise, self.rate, noise_suppression=True))
