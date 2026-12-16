import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from filelock import FileLock, Timeout

import scheduler
import search_api as search


class Discovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.output = Path(tmp.name) / "results.json"
        self.enterContext(patch.multiple(search, OUTPUT=self.output, API_KEY="test"))
        self.enterContext(patch.object(search, "get_originals", return_value=[
            {"id": 1, "title": "Older"}, {"id": 2, "title": "Newer"}
        ]))
        self.enterContext(patch.object(search, "load_original_frames", return_value=[]))
        self.collect = self.enterContext(patch.object(search, "collect_candidates"))
        self.collect.return_value = ({"x": {"title": "Newer", "url": "https://example.org/x"}}, 1, [])
        self.old = {"original_id": 1, "url": "https://example.org/x", "status": "reviewed"}
        search.save_results([self.old])

    def test_targeted_search_keeps_other_history_and_deduplicates(self):
        report = search.search_report(2)
        self.collect.assert_called_once_with({"id": 2, "title": "Newer"})
        self.assertIn(self.old, search.load_previous_results())
        self.assertEqual(report["new_results"], 1)
        self.assertEqual(search.search_report(2)["new_results"], 0)
        self.assertEqual([r["original_id"] for r in search.run_search(2)], [2])
        self.assertEqual(len(search.load_previous_results()), 2)

    def test_unknown_id_does_not_trigger_full_search(self):
        with self.assertRaises(LookupError):
            search.search_report(999)
        self.collect.assert_not_called()

    def test_busy(self):
        with FileLock(str(self.output) + ".lock"), self.assertRaises(Timeout):
            search.search_report(2)
        self.collect.assert_not_called()

    def test_scheduler_status_and_stale_history(self):
        with patch.object(scheduler, "start_run"), patch.object(scheduler, "finish_run"), \
                patch.object(scheduler, "verify_candidates", return_value={}) as verify:
            for successes, errors, status in [(0, ["timeout"], "failed"),
                                               (1, ["timeout"], "partial"),
                                               (1, [], "success")]:
                with self.subTest(status=status):
                    self.collect.return_value = ({}, successes, errors)
                    result = scheduler.scheduled_search()
                    self.assertEqual(result["status"], status)
                    verify.assert_called_with([])
                    self.assertEqual(search.load_previous_results()[0]["status"], "reviewed")
