import csv
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch, sentinel

import prematch_doppie as prematch
import raccolta_auto as raccolta


class RotazioneChiavi(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.uso = Path(directory.name) / "uso.csv"
        self.now = datetime(2026, 12, 8, tzinfo=timezone.utc)
        self.enterContext(patch.object(raccolta, "USO", str(self.uso)))
        self.enterContext(patch.object(prematch, "USO", self.uso))
        self.enterContext(patch.object(raccolta.rq, "adesso", return_value=self.now))
        self.keys = [sentinel.one, sentinel.two, sentinel.three, sentinel.four, sentinel.five]

    def ledger(self, counts):
        with self.uso.open("w", newline="") as stream:
            writer = csv.writer(stream, delimiter=";")
            writer.writerow(prematch.HEADER)
            for slot, n in enumerate(counts, start=1):
                writer.writerow([self.now.isoformat(), "raccolta", slot, n])

    def test_collection_falls_back_to_fifth_and_persists_both_attempts(self):
        self.ledger([230, 230, 230, 229, 229])
        counter = raccolta.Contatore(230, self.keys)
        with patch.object(raccolta.rq, "scarica", side_effect=[RuntimeError("HTTP 429"), 1]) as fetch:
            self.assertEqual(counter.scarica("odds", {}), 1)
            self.assertEqual([call.args[2] for call in fetch.call_args_list], self.keys[3:])
            with self.assertRaises(SystemExit):
                counter.scarica("odds", {})
        counter.salva("raccolta")
        self.assertEqual(prematch.allocate(self.keys, self.now, 230), [])
        self.assertEqual(list(raccolta.Contatore(230, self.keys).usate.values()), [230] * 5)

    def test_prematch_spans_fourth_and_fifth(self):
        self.ledger([230, 230, 230, 229, 229])
        self.assertEqual(prematch.allocate(self.keys, self.now, 230), [3, 4])

    def test_unset_fourth_does_not_renumber_fifth(self):
        with patch.dict("os.environ", {"ODDSPAPI_KEY_3": "3", "ODDSPAPI_KEY_5": "5"}, clear=True):
            keys = raccolta.chiavi_configurate()
        # Lo slot storico 1 continua a identificare il primo secret configurato.
        self.assertEqual(keys, ["3", "", "", "", "5"])
        self.ledger([230])
        self.assertEqual(prematch.allocate(keys, self.now, 230), [4, 4])
        with patch.object(raccolta.rq, "scarica") as fetch:
            raccolta.Contatore(230, keys).scarica("odds", {})
            fetch.assert_called_once_with("odds", {}, keys[4])

    def test_old_ledger_and_three_keys(self):
        self.ledger([230, 229, 228])
        self.assertEqual(prematch.allocate(self.keys[:3], self.now, 230), [1, 2])
