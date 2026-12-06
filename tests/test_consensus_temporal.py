import unittest
from analisi_v90 import consensus_summary, temporal_checks

class ConsensusTests(unittest.TestCase):
    def setUp(self):
        self.v = [dict(event_id="e", market="BTTS", response_hash="h",
                       state="VERIFIED", bookmaker=b, power=(p,1-p))
                  for b,p in zip(("pinnacle","1xbet","betano","sbobet","bwin"),(.5,.55,.6,.65,.7))]
    def test_mean_and_loo(self):
        r=consensus_summary(self.v,"e","BTTS","h")
        self.assertEqual(r["n_book"],5)
        self.assertAlmostEqual(r["mean"][0],.6)
        self.assertAlmostEqual(r["loo_min"][0],.575)
        self.assertAlmostEqual(r["loo_max"][0],.625)
    def test_insufficient(self):
        self.assertIsNone(consensus_summary(self.v[:4],"e","BTTS","h"))
    def test_excluded(self):
        for change in (dict(bookmaker="bet365"),dict(state="INCOMPLETE"),dict(response_hash="other")):
            v=self.v[:4]+[dict(self.v[4],**change)]
            self.assertIsNone(consensus_summary(v,"e","BTTS","h"))
    def test_duplicate(self):
        self.assertEqual(consensus_summary(self.v+self.v,"e","BTTS","h")["n_book"],5)
        with self.assertRaises(ValueError):
            consensus_summary(self.v+[dict(self.v[0],power=(.4,.6))],"e","BTTS","h")

class TemporalTests(unittest.TestCase):
    def setUp(self):
        self.t="2026-12-06T10:00:00Z"
        self.row=dict(acquired_at_utc="2026-12-06T09:00:00Z",calcio_inizio_utc="2026-12-06T11:00:00Z",changed_at_utc="2026-12-03T09:00:00Z")
    def test_boundaries(self):
        self.assertEqual(temporal_checks(self.row,self.t,"2026-12-06T10:30:00Z"),([],["PREZZO_FERMO"]))
    def test_stale(self):
        self.assertIn("QUOTA_VECCHIA",temporal_checks(dict(self.row,acquired_at_utc="2026-12-06T08:59:59Z"),self.t)[0])
    def test_future(self):
        self.assertIn("FUTURE_SNAPSHOT",temporal_checks(dict(self.row,acquired_at_utc="2026-12-06T10:00:01Z"),self.t)[0])
    def test_margin(self):
        self.assertIn("FINAL_MARGIN",temporal_checks(self.row,self.t,"2026-12-06T10:30:01Z")[0])
    def test_naive(self):
        with self.assertRaises(ValueError):
            temporal_checks(self.row,"2026-12-06T10:00:00")
    def test_rome_summer(self):
        row=dict(acquired_at_utc="2026-07-01T21:59:00Z",calcio_inizio_utc="2026-07-03T21:59:00Z")
        self.assertIn("CALENDAR_WINDOW",temporal_checks(row,"2026-07-01T21:59:00Z")[0])
