import unittest
from threading import Event
from unittest.mock import patch

from app.ai import semantic
from app.schemas.matching import Requirements
from app.utils.alignment import evaluate


class MatchingRuntime(unittest.TestCase):
    def test_direct_match_skips_encoder(self):
        job = Requirements(responsibilities=["Build REST APIs"])
        with patch("app.utils.alignment.similarities") as compare:
            report = evaluate(job, "Projects\nBuild REST APIs")
            compare.assert_not_called()
            self.assertEqual(report["score"], 100)
            self.assertFalse(report["fallback"])

    def test_timeout_keeps_slot_until_finished(self):
        release = Event()
        try:
            with patch.object(semantic, "TIMEOUT", 0.03), patch.object(
                semantic, "_compare", side_effect=lambda *_: release.wait(2)
            ) as compare:
                self.assertIsNone(semantic.similarities(["a"], ["b"]))
                self.assertIsNone(semantic.similarities(["c"], ["d"]))
                self.assertEqual(compare.call_count, 1)
        finally:
            release.set()
            semantic._pool.submit(lambda: None).result(timeout=3)

    def test_failure_preserves_direct_evidence(self):
        job = Requirements(required=["Python"], responsibilities=["Design databases"])
        with patch.object(semantic, "_compare", side_effect=RuntimeError):
            report = evaluate(job, "Projects\nBuilt an API using Python")
            self.assertTrue(report["fallback"])
            self.assertEqual(report["components"]["required"]["score"], 100)

    @unittest.skipUnless((semantic.ROOT / "tokenizer.json").exists(), "Provision MiniLM first")
    def test_local_model_and_cache(self):
        semantic._cache.clear()
        query = ["Build REST APIs"]
        passage = ["Developed RESTful web services for payments"]
        score = semantic.similarities(query, passage)
        self.assertGreaterEqual(score[0, 0], 0.41)
        with patch.object(semantic, "encoder", side_effect=AssertionError):
            self.assertEqual(score[0, 0], semantic.similarities(query, passage)[0, 0])
