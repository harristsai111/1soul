import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agent  # noqa: E402
from data import PEOPLE  # noqa: E402


def pair(intros, a, b):
    return next((i for i in intros if {i["a"]["id"], i["b"]["id"]} == {a, b}), None)


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.consent = agent.default_consent()

    def test_tiny_gig_cross_app(self):
        intro = agent.introduce("maya", "tom", self.consent)
        conn = intro["connections"][0]
        self.assertEqual(conn["type"], "tiny_gig")
        self.assertIn("numbers thirteen and fourteen", conn["message"])

    def test_mainstream_artist_is_not_a_connection(self):
        self.assertIsNone(agent.introduce("maya", "priya", self.consent))

    def test_never_tried_bouldering(self):
        conn = agent.introduce("priya", "jonas", self.consent)["connections"][0]
        self.assertEqual(conn["type"], "never_tried")
        self.assertIn("40 bouldering videos", conn["message"])

    def test_same_sentence_reason(self):
        same = agent.introduce("maya", "ada", self.consent)["connections"]
        self.assertIn("same_sentence_same_reason", [c["type"] for c in same])
        diff = agent.introduce("maya", "elena", self.consent)["connections"][0]
        self.assertEqual(diff["type"], "same_sentence_different_reason")

    def test_pnl_matches_shape_and_hides_amounts(self):
        intro = agent.introduce("jonas", "elena", self.consent)
        conn = next(c for c in intro["connections"] if c["type"] == "twin_charts")
        dumped = json.dumps(intro)
        for pid in ("jonas", "elena"):
            for v in PEOPLE[pid]["signals"][-1 if pid == "jonas" else 0]["weekly"]:
                if abs(v) >= 100:
                    self.assertNotIn(f"{v},", dumped.replace(" ", ""))
            self.assertNotIn("weekly", conn["shared"][pid])
        self.assertIsNone(pair(agent.best_introductions(self.consent), "sam", "elena"))

    def test_unshared_signals_are_ignored(self):
        self.consent["tom"].discard("tom-yt-1")
        self.assertIsNone(agent.introduce("maya", "tom", self.consent))

    def test_messages_are_unique_per_pair(self):
        msgs = [c["message"] for i in agent.best_introductions(self.consent) for c in i["connections"]]
        self.assertEqual(len(msgs), len(set(msgs)))


if __name__ == "__main__":
    unittest.main()
