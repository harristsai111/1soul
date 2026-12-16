"""1soul prototype server (stdlib only). Run: python3 server.py [port]"""

import json
import sys
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import agent
from data import PEOPLE

STATIC = Path(__file__).parent / "static"
SIGNALS = {
    pid: {s["id"] for s in p["signals"]} | {s["id"] + "-note" for s in p["signals"] if s["kind"] == "highlight"}
    for pid, p in PEOPLE.items()
}


def own_profile(pid, consent):
    person = PEOPLE[pid]
    return {
        "id": pid, "name": person["name"], "city": person["city"],
        "signals": [agent.private_view(s) for s in person["signals"]],
        "shared": sorted(consent[pid]),
    }


def selected_replays(songs):
    """At most one chosen track per demo member. Never accept a listening history."""
    if not isinstance(songs, dict):
        raise ValueError
    replays = {}
    for pid, song in songs.items():
        if pid not in PEOPLE or not isinstance(song, dict) or set(song) != {"artist", "track", "plays"}:
            raise ValueError
        artist, track, plays = song["artist"], song["track"], song["plays"]
        if not all(isinstance(s, str) and s.strip() and len(s) <= 160 for s in (artist, track)):
            raise ValueError
        if type(plays) is not int or not 2 <= plays <= 1_000_000:
            raise ValueError
        replays[pid] = agent.spotify_replay(artist.strip(), track.strip(), plays)
    return replays


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC), **kwargs)

    def log_message(self, *_):
        pass

    def _consent(self):
        # Only fictional signal IDs live in the browser session, never real replays.
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        if "soul_shares" not in cookie:
            return agent.default_consent()
        selected = set(cookie["soul_shares"].value.split("."))
        return {pid: ids & selected for pid, ids in SIGNALS.items()}

    def _json(self, payload, status=200, consent=None):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if consent is not None:
            selected = ".".join(sorted(sid for ids in consent.values() for sid in ids))
            self.send_header("Set-Cookie", f"soul_shares={selected}; Path=/api; HttpOnly; SameSite=Strict")
        self.end_headers()
        self.wfile.write(body)

    def _introductions(self, viewer, replays=None):
        consent = self._consent()
        if viewer is None:
            return self._json(agent.best_introductions(consent, replays))
        if viewer not in PEOPLE:
            return self._json({"error": "unknown person"}, 404)
        return self._json(agent.introductions_for(viewer, consent, replays))

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/api/people":
            return self._json([{"id": k, "name": p["name"], "city": p["city"]} for k, p in PEOPLE.items()])
        if url.path == "/api/me":
            if q.get("id") not in PEOPLE:
                return self._json({"error": "unknown person"}, 404)
            return self._json(own_profile(q["id"], self._consent()))
        if url.path == "/api/introductions":
            return self._introductions(q.get("for"))
        return super().do_GET()

    def do_POST(self):
        url = urlparse(self.path)
        if url.path not in ("/api/share", "/api/introductions", "/api/reset"):
            return self._json({"error": "not found"}, 404)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= 16384:
                return self._json({"error": "only individual selections are accepted"}, 413)
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, UnicodeDecodeError):
            return self._json({"error": "body must be JSON"}, 400)
        if not isinstance(body, dict):
            return self._json({"error": "body must be a JSON object"}, 400)
        if url.path == "/api/reset":
            return self._json({"reset": True}, consent=agent.default_consent())
        if url.path == "/api/introductions":
            try:
                replays = selected_replays(body)
            except ValueError:
                return self._json({"error": "select one replayed song per person"}, 400)
            viewer = parse_qs(url.query).get("for", [None])[0]
            return self._introductions(viewer, replays)

        pid, sid, shared = body.get("id"), body.get("signal_id"), body.get("shared")
        if not isinstance(pid, str) or pid not in PEOPLE:
            return self._json({"error": "unknown person"}, 400)
        consent = self._consent()
        if sid == "all" and shared is False:
            consent[pid].clear()
        elif not isinstance(sid, str) or sid not in SIGNALS[pid]:
            return self._json({"error": "unknown signal"}, 400)
        elif not isinstance(shared, bool):
            return self._json({"error": "'shared' must be true or false"}, 400)
        elif shared:
            if sid.endswith("-note") and sid.removesuffix("-note") not in consent[pid]:
                return self._json({"error": "share the highlight first"}, 400)
            consent[pid].add(sid)
        else:
            consent[pid].discard(sid)
            consent[pid].discard(sid + "-note")
        return self._json(own_profile(pid, consent), consent=consent)


def make_server(port, host="127.0.0.1"):
    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"1soul running on http://localhost:{port}")
    make_server(port).serve_forever()
