import unittest
from analisi_v90 import devig, double_chance

class NumericalTests(unittest.TestCase):
    def test_normalization(self):
        for quotes in [(1.8, 2.0), (1.4, 4.5, 8.0), (2.5, 3.2, 2.8)]:
            for p in devig(quotes).values():
                self.assertAlmostEqual(sum(p), 1, places=9)
                self.assertTrue(all(x*q < 1 for x,q in zip(p,quotes)))
    def test_symmetric(self):
        for p in devig((1.9,1.9)).values():
            self.assertAlmostEqual(p[0], .5, places=9)
    def test_invalid(self):
        for q in [(2,2),(3,3),(1,2),(float("nan"),2)]:
            with self.assertRaises(ValueError):
                devig(q)
    def test_double_chance(self):
        for actual, expected in zip(double_chance((.5,.3,.2)),(.8,.7,.5)):
            self.assertAlmostEqual(actual,expected)
if __name__ == "__main__":
    unittest.main()
