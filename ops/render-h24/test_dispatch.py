import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import dispatch as d

TOKEN = "github_pat_fixture"
START = datetime(2026, 12, 31, 0, 3, tzinfo=timezone.utc)
OWNER = {"login": "scrubsleft"}
META = {"id": 467137511, "path": ".github/workflows/snapshot-live-light.yml", "state": "active"}


class Timer(unittest.TestCase):
    def setUp(self):
        mock = patch.object(d, "request")
        self.addCleanup(mock.stop)
        self.api = mock.start()

    def test_public_check(self):
        self.api.return_value = META
        self.assertIn("TOKEN_PENDING NO_DISPATCH", d.tick(START, "check", ""))
        self.api.assert_called_once_with(d.WORKFLOW, "")

    @patch("builtins.print")
    def test_verify_is_strictly_offline(self, _):
        with self.assertRaises(d.Stop):
            d.tick(START, "verify", "")
        self.api.assert_not_called()
        for minute in (0, 3, 26, 53):
            self.api.reset_mock()
            self.api.side_effect = [OWNER, {"workflow_run_id": 41}]
            self.assertIn("OFFLINE run=41",d.tick(START.replace(minute=minute), "verify", TOKEN))
            self.assertEqual(self.api.call_count, 2)
            self.api.assert_called_with(d.WORKFLOW+"/dispatches", TOKEN, {"ref": "main", "inputs": {
                "stage": "verify", "confirm": "PAPER_ONLY"}})

    def test_check_owner(self):
        self.api.side_effect = [OWNER, META]
        self.assertEqual(d.tick(START, "check", TOKEN), "CHECK_OWNER_OK NO_DISPATCH")
        self.assertEqual([len(c.args) for c in self.api.call_args_list], [2, 2])

    def test_no_write_on_mismatch(self):
        for info in (dict(META, state="disabled_manually"), dict(META, id=1), dict(META, path="bad")):
            self.api.return_value = info
            with self.assertRaises(d.Stop):
                d.tick(START, "check", "")
        self.api.return_value = {"login": "other"}
        with self.assertRaises(d.Stop):
            d.tick(START, "capture", TOKEN)
        self.assertTrue(all(len(c.args) == 2 for c in self.api.call_args_list))

    def test_fail_closed(self):
        for mode, token in (("bad", TOKEN), ("capture", ""), ("capture", "classic"), ("capture", TOKEN+" ")):
            with self.assertRaises(d.Stop):
                d.tick(START, mode, token)
        self.api.assert_not_called()

    @patch("builtins.print")
    def test_all_slots_and_rollover(self, _):
        for i in range(145):
            slot = START + timedelta(minutes=i*10)
            self.api.reset_mock()
            self.api.side_effect = [OWNER, {"workflow_run_id": 42}]
            self.assertIn("ACCEPTED", d.tick(slot + timedelta(seconds=119), "capture", TOKEN))
            self.assertEqual(self.api.call_count, 2)
            self.api.assert_called_with(d.WORKFLOW+"/dispatches", TOKEN, {"ref": "main", "inputs": {
                "stage": "capture", "confirm": "PAPER_ONLY",
                "expected_slot_utc": slot.strftime("%Y-%m-%dT%H:%MZ")}})

    def test_no_late_or_early_replay(self):
        self.api.return_value = OWNER
        for seconds in (-180, -1, 120, 599):
            with self.assertRaises(d.Stop):
                d.tick(START + timedelta(seconds=seconds), "capture", TOKEN)
        self.assertTrue(all(len(c.args) == 2 for c in self.api.call_args_list))

    @patch("builtins.print")
    def test_no_blind_retry(self, _):
        for error in (TimeoutError(), d.Stop("HTTP_403"), d.Stop("HTTP_502"), {}, {"workflow_run_id": True}):
            self.api.reset_mock()
            self.api.side_effect = [OWNER, error]
            with self.assertRaises((TimeoutError, d.Stop)):
                d.tick(START, "capture", TOKEN)
            self.assertEqual(self.api.call_count, 2)


if __name__ == "__main__":
    unittest.main()
