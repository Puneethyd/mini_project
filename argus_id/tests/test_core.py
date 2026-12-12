import unittest
from core import compare
class Matching(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(compare([0,123,456],[0,123,456])['score'],1)
    def test_unrelated(self):
        self.assertEqual(compare([0]*4,[(1<<64)-1]*4)['score'],0)
    def test_clip(self):
        a=[0,(1<<64)-1,0xaaaaaaaaaaaaaaaa,0x5555555555555555,0x123456789abcdef0]
        self.assertEqual(compare(a,a[1:4])['matched_samples'],3)
