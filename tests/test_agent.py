import http.cookiejar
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
        self.consent["maya"].add("maya-sp-2")
        self.assertIsNone(agent.introduce("maya", "priya", self.consent))

    def test_combined_pitch_tracks_both_choices(self):
        top = agent.introductions_for("maya", self.consent)[0]
        self.assertEqual(top["b"]["id"], "ada")
        self.assertIn("151", top["reason"])
        self.assertIn("152", top["messages"][0])
        self.assertEqual(len(set(top["messages"])), 2)
        for draft in top["messages"]:
            self.assertIn("Cold Kettle", draft)
            self.assertIn("Middlemarch", draft)

        self.consent["ada"].remove("ada-sp-1")
        remaining = agent.introduce("maya", "ada", self.consent)
        self.assertIn("Middlemarch", remaining["messages"][0])
        self.assertNotIn("Cold Kettle", json.dumps(remaining))
        self.consent["maya"].remove("maya-er-1")
        self.assertIsNone(agent.introduce("maya", "ada", self.consent))

    def test_either_reader_can_withhold_the_note_but_keep_the_highlight(self):
        for pid in ("maya", "ada"):
            consent = agent.default_consent()
            consent[pid].remove(f"{pid}-er-1-note")
            for sender, recipient in (("maya", "ada"), ("ada", "maya")):
                intro = agent.introduce(sender, recipient, consent)
                self.assertIn("same_sentence", types(intro))
                self.assertNotIn("kindness", json.dumps(intro))
                self.assertNotIn('"note":', json.dumps(intro))
                self.assertIn("Middlemarch", intro["messages"][0])

    def test_selected_replays_resolve_known_bands_and_new_exact_songs(self):
        new = agent.spotify_replay("  the lantern hours  ", "Cold Kettle", 7)
        replay = agent.introduce("sam", "tom", self.consent, {"sam": new})
        self.assertIn("tiny_gig", types(replay))
        songs = {
            "maya": agent.spotify_replay("The Specks", "For Two", 13),
            "priya": agent.spotify_replay("the specks", "for two", 4),
        }
        match = agent.introduce("maya", "priya", self.consent, songs)
        self.assertEqual(types(match), ["same_track"])
        self.assertIn("17", match["reason"])
        self.assertNotIn("monthly listeners", match["reason"])
        songs["priya"] = agent.spotify_replay("The Specks", "For Three", 4)
        self.assertIsNone(agent.introduce("maya", "priya", self.consent, songs))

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

    def test_correlated_charts_need_not_have_the_same_low_and_high(self):
        conn = agent._pnl({"shape": [-1, -.98, .2, .99, 1]}, {"shape": [-.98, -1, .2, 1, .99]})
        self.assertIsNotNone(conn)
        self.assertNotIn("same low", json.dumps(conn))
        self.assertIsNone(agent._pnl({"shape": [1] * 6}, {"shape": [1] * 6}))

    def test_unshared_signals_are_ignored(self):
        self.consent["tom"].discard("tom-yt-1")
        self.assertNotIn("tiny_gig", types(agent.introduce("maya", "tom", self.consent)))

    def test_messages_are_unique_per_pair(self):
        seen = {}
        for sender in PEOPLE:
            for intro in agent.introductions_for(sender, self.consent):
                pair = {sender, intro["b"]["id"]}
                for message in intro["messages"]:
                    self.assertEqual(seen.setdefault(message, pair), pair, message)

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
        cls.httpd.server_close()

    def setUp(self):
        cookies = urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        self.client = urllib.request.build_opener(cookies)

    def get(self, path):
        with self.client.open(self.base + path) as r:
            return json.load(r)

    def post(self, body, path="/api/share"):
        req = urllib.request.Request(self.base + path, data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with self.client.open(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.load(e)

    def test_switchable_profiles_never_return_amounts_or_totals(self):
        for pid in ("elena", "jonas", "sam"):
            profile = self.get(f"/api/me?id={pid}")
            signal = next(s for s in profile["signals"] if s["kind"] == "pnl")
            self.assertNotIn("weekly", signal)
            self.assertNotIn("total", signal)
            self.assertEqual(len(signal["shape"]), len(weekly_amounts(pid)))
            self.assertTrue(all(-1 <= v <= 1 for v in signal["shape"]))

    def test_introductions_never_return_weekly_amounts(self):
        self.assertNotIn('"weekly":', json.dumps(self.get("/api/introductions")))

    def test_share_toggle(self):
        status, me = self.post(json.dumps({"id": "tom", "signal_id": "tom-yt-1", "shared": False}).encode())
        self.assertEqual(status, 200)
        self.assertNotIn("tom-yt-1", me["shared"])
        pairs = {(i["a"]["id"], i["b"]["id"]) for i in self.get("/api/introductions")}
        self.assertNotIn(("maya", "tom"), pairs)

    def test_browser_choices_are_independent_and_resettable(self):
        self.post(b'{"id":"maya","signal_id":"all","shared":false}')
        self.assertEqual(self.get("/api/introductions?for=maya"), [])
        with urllib.request.urlopen(self.base + "/api/introductions?for=maya") as other:
            self.assertTrue(json.load(other))
        self.post(b"{}", "/api/reset")
        self.assertTrue(self.get("/api/introductions?for=maya"))

    def test_reenabling_highlight_does_not_restore_note_consent(self):
        self.post(b'{"id":"ada","signal_id":"ada-er-1","shared":false}')
        status, _ = self.post(b'{"id":"ada","signal_id":"ada-er-1-note","shared":true}')
        self.assertEqual(status, 400)
        self.post(b'{"id":"ada","signal_id":"ada-er-1","shared":true}')
        self.assertNotIn("kindness", json.dumps(self.get("/api/introductions?for=ada")))

    def test_only_selected_song_fields_allowed_and_not_retained(self):
        path = "/api/introductions?for=sam"
        song = {"artist": "The Lantern Hours", "track": "Cold Kettle", "plays": 5}
        status, matches = self.post(json.dumps({"sam": song}).encode(), path)
        self.assertEqual(status, 200)
        self.assertTrue(any(i["b"]["id"] == "tom" for i in matches))
        self.assertFalse(any(i["b"]["id"] == "tom" for i in self.get(path)))
        for invalid in (dict(song, history=[]), dict(song, plays=True), dict(song, plays=1), dict(song, artist=" ")):
            self.assertEqual(self.post(json.dumps({"sam": invalid}).encode(), path)[0], 400)

    def test_share_rejects_bad_input(self):
        self.assertEqual(self.post(b"not json")[0], 400)
        self.assertEqual(self.post(b"[1]")[0], 400)
        self.assertEqual(self.post(json.dumps({"id": "maya", "signal_id": "tom-yt-1", "shared": True}).encode())[0], 400)
        status, _ = self.post(json.dumps({"id": "maya", "signal_id": "maya-sp-1", "shared": "false"}).encode())
        self.assertEqual(status, 400)
        self.assertIn("maya-sp-1", self.get("/api/me?id=maya")["shared"])


if __name__ == "__main__":
    unittest.main()
