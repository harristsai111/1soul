import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import agent  # noqa: E402
import server  # noqa: E402
from data import PEOPLE  # noqa: E402


def weekly_amounts(pid):
    return next(s["weekly"] for s in PEOPLE[pid]["signals"] if s["kind"] == "pnl")


def types(intro):
    return [c["type"] for c in intro["connections"]] if intro else []


class AgentTest(unittest.TestCase):
    def setUp(self):
        self.consent = agent.default_consent()

    def test_tiny_gig_cross_app(self):
        conn = agent.introduce("maya", "tom", self.consent)["connections"][0]
        self.assertEqual(conn["type"], "tiny_gig")
        self.assertTrue(conn["message"].startswith("I've had Cold Kettle on repeat"))
        self.assertIn("numbers thirteen and fourteen", conn["message"])
        reverse = agent.introduce("tom", "maya", self.consent)["connections"][0]
        self.assertTrue(reverse["message"].startswith("I saved The Lantern Hours"))

    def test_same_rare_band_different_song(self):
        self.assertEqual(types(agent.introduce("maya", "noor", self.consent)), ["same_band_different_song"])

    def test_mainstream_artist_is_not_a_connection(self):
        self.assertIsNone(agent.introduce("maya", "priya", self.consent))

    def test_never_tried_bouldering(self):
        conn = agent.introduce("priya", "jonas", self.consent)["connections"][0]
        self.assertEqual(conn["type"], "never_tried")
        self.assertIn("40 bouldering videos and climbed zero walls", conn["message"])

    def test_hobby_wording_follows_topic(self):
        conn = next(c for c in agent.introduce("noor", "tom", self.consent)["connections"]
                    if c["type"] == "first_go_guide")
        self.assertIn("sourdough", conn["message"])
        self.assertNotIn("climb", conn["message"] + " ".join(conn["why"]))

    def test_same_sentence_reason(self):
        self.assertIn("same_sentence_same_reason", types(agent.introduce("maya", "ada", self.consent)))
        diff = agent.introduce("maya", "elena", self.consent)["connections"][0]
        self.assertEqual(diff["type"], "same_sentence_different_reason")
        self.assertIn("George Eliot", diff["message"])

    def test_highlight_message_quotes_the_actual_sentence(self):
        line = "It is a truth universally acknowledged, that a single man in possession of a good fortune, must be in want of a wife."
        a = {"owner": "maya", "label": line, "book": "Pride and Prejudice", "author": "Jane Austen", "note": "money and marriage"}
        b = dict(a, owner="ada", note="irony as armour")
        msg = agent._highlight(a, b)["message"]
        self.assertIn("must be in want of a wife", msg)
        self.assertNotIn("difficult", msg)

    def test_pnl_matches_shape_and_hides_amounts(self):
        intro = agent.introduce("jonas", "elena", self.consent)
        self.assertIn("twin_charts", types(intro))
        numbers = set(json.dumps(intro).replace(",", " ").replace("]", " ").replace("[", " ").split())
        for pid in ("jonas", "elena"):
            for v in weekly_amounts(pid):
                if v:
                    self.assertNotIn(str(v), numbers)
        self.assertNotIn("twin_charts", types(agent.introduce("sam", "elena", self.consent)))

    def test_unshared_signals_are_ignored(self):
        self.consent["tom"].discard("tom-yt-1")
        self.assertNotIn("tiny_gig", types(agent.introduce("maya", "tom", self.consent)))

    def test_messages_are_unique_per_pair(self):
        msgs = [c["message"] for i in agent.best_introductions(self.consent) for c in i["connections"]]
        self.assertEqual(len(msgs), len(set(msgs)))

    def test_introductions_for_puts_viewer_first(self):
        for intro in agent.introductions_for("jonas", self.consent):
            self.assertEqual(intro["a"]["id"], "jonas")
            self.assertTrue(all(c["from"] == "jonas" for c in intro["connections"]))


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.make_server(0, "127.0.0.1")
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def setUp(self):
        server.CONSENT.clear()
        server.CONSENT.update(agent.default_consent())

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return json.load(r)

    def post(self, body):
        req = urllib.request.Request(self.base + "/api/share", data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_profile_never_returns_weekly_amounts(self):
        raw = json.dumps(self.get("/api/me?id=elena"))
        self.assertNotIn('"weekly":', raw)
        self.assertIn(str(sum(weekly_amounts("elena"))), raw)

    def test_introductions_never_return_weekly_amounts(self):
        self.assertNotIn('"weekly":', json.dumps(self.get("/api/introductions")))

    def test_share_toggle(self):
        status, me = self.post(json.dumps({"id": "tom", "signal_id": "tom-yt-1", "shared": False}).encode())
        self.assertEqual(status, 200)
        self.assertNotIn("tom-yt-1", me["shared"])
        pairs = {(i["a"]["id"], i["b"]["id"]) for i in self.get("/api/introductions")}
        self.assertNotIn(("maya", "tom"), pairs)

    def test_share_rejects_bad_input(self):
        self.assertEqual(self.post(b"not json")[0], 400)
        self.assertEqual(self.post(b"[1]")[0], 400)
        self.assertEqual(self.post(json.dumps({"id": "maya", "signal_id": "tom-yt-1", "shared": True}).encode())[0], 400)
        status, _ = self.post(json.dumps({"id": "maya", "signal_id": "maya-sp-1", "shared": "false"}).encode())
        self.assertEqual(status, 400)
        self.assertIn("maya-sp-1", server.CONSENT["maya"])


if __name__ == "__main__":
    unittest.main()
