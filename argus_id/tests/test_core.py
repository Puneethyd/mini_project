import random
import unittest

from core import MIN_MATCHES, SAMPLE_FPS, compare


class Matching(unittest.TestCase):
    def setUp(self):
        rng = random.Random(42)
        self.frames = [rng.getrandbits(64) for _ in range(36)]

    def test_exact(self):
        self.assertEqual(compare(self.frames, self.frames)["score"], 1)

    def test_unrelated(self):
        self.assertEqual(compare([0]*20, [(1 << 64)-1]*20)["score"], 0)

    def test_clip(self):
        result = compare(self.frames, self.frames[8:24])
        self.assertEqual(result["matched_samples"], 16)
        self.assertEqual(result["offset_seconds_approx"], 8 / SAMPLE_FPS)
        self.assertEqual(result["candidate_coverage"], 1)

    def test_short_clip(self):
        self.assertEqual(compare(self.frames, self.frames[:MIN_MATCHES-1])["score"], 0)

    def test_equal_hit_counts_prefer_clean_overlap(self):
        a = (1 << 31) - 1
        result = compare([a << 31]*8 + [a]*12, [a]*20)
        self.assertEqual(result["score"], 1)
        self.assertEqual(result["overlap_samples"], 12)

    def test_qualifying_overlap_beats_more_noisy_hits(self):
        # At offset zero 13/20 hits fail. At offset eight 12/12 pass.
        result = compare([0] + [(1 << 64)-1]*7 + [0]*12, [0]*20)
        self.assertEqual(result["score"], 1)
