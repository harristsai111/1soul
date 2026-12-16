"""1soul prototype server (stdlib only). Run: python3 server.py [port]"""

import json
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import agent
from data import PEOPLE

STATIC = Path(__file__).parent / "static"
CONSENT = agent.default_consent()
LOCK = threading.Lock()


def own_profile(pid):
    person = PEOPLE[pid]
    return {
        "id": pid, "name": person["name"], "city": person["city"],
        "signals": [agent.private_view(s) for s in person["signals"]],
        "shared": sorted(CONSENT[pid]),
    }


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC), **kwargs)

    def log_message(self, *_):
        pass

    def _json(self, payload, status=200):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/api/people":
            return self._json([{"id": k, "name": p["name"], "city": p["city"]} for k, p in PEOPLE.items()])
        if url.path == "/api/me":
            if q.get("id") not in PEOPLE:
                return self._json({"error": "unknown person"}, 404)
            with LOCK:
                return self._json(own_profile(q["id"]))
        if url.path == "/api/introductions":
            with LOCK:
                consent = {k: set(v) for k, v in CONSENT.items()}
            viewer = q.get("for")
            if viewer:
                if viewer not in PEOPLE:
                    return self._json({"error": "unknown person"}, 404)
                return self._json(agent.introductions_for(viewer, consent))
            return self._json(agent.best_introductions(consent))
        return super().do_GET()

    def do_POST(self):
        if urlparse(self.path).path != "/api/share":
            return self._json({"error": "not found"}, 404)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, UnicodeDecodeError):
            return self._json({"error": "body must be JSON"}, 400)
        if not isinstance(body, dict):
            return self._json({"error": "body must be a JSON object"}, 400)
        pid, sid, shared = body.get("id"), body.get("signal_id"), body.get("shared")
        if pid not in PEOPLE or sid not in {s["id"] for s in PEOPLE[pid]["signals"]}:
            return self._json({"error": "unknown signal"}, 400)
        if not isinstance(shared, bool):
            return self._json({"error": "'shared' must be true or false"}, 400)
        with LOCK:
            (CONSENT[pid].add if shared else CONSENT[pid].discard)(sid)
            profile = own_profile(pid)
        return self._json(profile)


def make_server(port, host="0.0.0.0"):
    return ThreadingHTTPServer((host, port), Handler)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print(f"1soul running on http://localhost:{port}")
    make_server(port).serve_forever()
