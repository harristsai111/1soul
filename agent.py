"""The 1soul matchmaking agent.

Finds pairs of people whose *shared* app signals point at the same thing,
explains the connection, and drafts a first message only those two could get.
Only signals both people chose to share are ever read, and raw trading
amounts never leave this module.
"""

import math
import re
from itertools import combinations

from data import APPS, BANDS, PEOPLE, TOPICS

MAINSTREAM_LISTENERS = 100_000
PNL_MIN_CORRELATION = 0.9
SAME_REASON_OVERLAP = 0.3

_NUMBER_WORDS = ("zero one two three four five six seven eight nine ten eleven twelve "
                 "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty").split()
_STOPWORDS = set("a an the is are of to for not and or it its in on at be but this that "
                 "i you we my your our real".split())


def number_word(n):
    return _NUMBER_WORDS[n] if 0 <= n < len(_NUMBER_WORDS) else str(n)


def default_consent():
    return {pid: {s["id"] for s in p["signals"]} for pid, p in PEOPLE.items()}


def shared_signals(pid, consent):
    allowed = consent.get(pid, set())
    return [s for s in PEOPLE[pid]["signals"] if s["id"] in allowed]


def pnl_shape(weekly):
    """Scale-free shape of a P&L series: each week as a fraction of the biggest move."""
    peak = max((abs(v) for v in weekly), default=0) or 1
    return [round(v / peak, 3) for v in weekly]


def private_view(signal):
    """A person's own signal as shown to them: P&L reduced to a total."""
    view = dict(signal, app_name=APPS[signal["app"]])
    if signal["kind"] == "pnl":
        view["total"] = sum(view.pop("weekly"))
    if signal["entity"] in BANDS:
        view["monthly_listeners"] = BANDS[signal["entity"]]["monthly_listeners"]
    return view


def public_view(signal):
    """What the other person may see of a shared signal: P&L reduced to its shape."""
    view = {k: v for k, v in signal.items() if k not in ("weekly", "owner")}
    if signal["kind"] == "pnl":
        view["shape"] = pnl_shape(signal["weekly"])
    view["app_name"] = APPS[signal["app"]]
    return view


def _pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return cov / (sx * sy) if sx and sy else 0.0


def _words(text):
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in _STOPWORDS}


def _note_overlap(a, b):
    wa, wb = _words(a), _words(b)
    return (len(wa & wb) / len(wa | wb) if wa | wb else 0.0), sorted(wa & wb)


def _quoted_list(words):
    quoted = [f"‘{w}’" for w in words]
    return quoted[0] if len(quoted) == 1 else ", ".join(quoted[:-1]) + " and " + quoted[-1]


def _excerpt(sentence, limit=90):
    """The memorable tail of a highlighted sentence, short enough to quote back."""
    sentence = sentence.strip().rstrip("?.!")
    if len(sentence) <= limit:
        return sentence
    clauses = [c.strip() for c in re.split(r"[,;:—]", sentence) if c.strip()]
    tail = clauses[-1]
    return tail if len(tail) <= limit else "…" + sentence[-limit:].lstrip()


def _upper_first(text):
    return text[:1].upper() + text[1:]


def _region(pid):
    return PEOPLE[pid]["city"].split(",")[-1].strip()


def _name(signal):
    return PEOPLE[signal["owner"]]["name"]


# --- connection finders: each returns a dict or None. `s_me` belongs to the sender. ---

def _band(s_me, s_you):
    band = BANDS.get(s_me["entity"], {"name": s_me["label"], "monthly_listeners": MAINSTREAM_LISTENERS + 1})
    listeners = band["monthly_listeners"]
    if listeners > MAINSTREAM_LISTENERS:
        return None
    name = band["name"]
    rarity = 1 - math.log10(max(listeners, 10)) / math.log10(MAINSTREAM_LISTENERS)
    rare_line = f"{name} has only {listeners:,} monthly listeners, so this isn't a coincidence of taste — it's a scene of two."
    apps = {s_me["app"], s_you["app"]}

    if apps == {"spotify", "youtube"}:
        sp, yt = (s_me, s_you) if s_me["app"] == "spotify" else (s_you, s_me)
        n = yt["audience"]
        listened = f"{sp['track']} on repeat ({sp['plays']} plays)"
        filmed = f"{name} playing to {number_word(n)} people at {yt['venue']}"
        if sp is s_me:
            opener = f"I've had {listened}, and you saved {filmed}."
        else:
            opener = f"I saved {filmed}, and you've had {listened}."
        return {
            "type": "tiny_gig", "headline": "A tiny gig", "score": 80 + 20 * rarity,
            "why": [
                f"{_name(sp)} has played {sp['track']} by {name} {sp['plays']} times on Spotify.",
                f"{_name(yt)} saved a YouTube clip of {filmed}.",
                rare_line,
            ],
            "message": f"{opener} Shall we be numbers {number_word(n + 1)} and {number_word(n + 2)} at their next gig?",
        }

    if apps == {"spotify"} and s_me["track"] == s_you["track"]:
        total = s_me["plays"] + s_you["plays"]
        b_side = " — a B-side —" if s_me.get("b_side") else ""
        return {
            "type": "same_track", "headline": "The same B-side on repeat" if b_side else "The same song on repeat",
            "score": 70 + 20 * rarity + (5 if b_side else 0),
            "why": [
                f"Both keep replaying {s_me['track']}{b_side} by {name} ({s_me['plays']} and {s_you['plays']} plays).",
                rare_line,
            ],
            "message": f"{s_me['plays']} plays of {s_me['track']} for me, {s_you['plays']} for you — {total} between us. "
                       f"Which line do you wait for?",
        }

    if apps == {"spotify"}:
        return {
            "type": "same_band_different_song", "headline": "Same tiny band, different favourite",
            "score": 60 + 20 * rarity,
            "why": [
                f"{_name(s_me)} keeps replaying {s_me['track']}; {_name(s_you)} keeps replaying {s_you['track']} — both by {name}.",
                rare_line,
            ],
            "message": f"You're on {s_you['track']} ({s_you['plays']} plays), I'm on {s_me['track']} ({s_me['plays']}) — "
                       f"same band, different song. "
                       f"Make the case for yours and I'll listen to it ten times this week?",
        }

    if apps == {"youtube"}:
        same_clip = s_me["video"] == s_you["video"]
        return {
            "type": "same_clip", "headline": "The same twelve-person gig" if same_clip else "Watching the same band",
            "score": 65 + 20 * rarity,
            "why": [
                f"Both saved {name} on YouTube" + (f" — the same clip from {s_me['venue']}." if same_clip else "."),
                rare_line,
            ],
            "message": f"We both saved {name} at {s_me['venue']}. Were you one of the {number_word(s_me['audience'])}?" if same_clip
                       else f"You saved {name} at {s_you['venue']}, I saved them at {s_me['venue']}. Next gig, same room?",
        }
    return None


def _hobby(s_me, s_you):
    topic = TOPICS.get(s_me["entity"])
    if not topic:
        return None
    me, you = s_me["owner"], s_you["owner"]
    place = topic["places"].get(_region(me), "a beginners' session near us")
    videos = topic["videos"]
    if not s_me["tried"] and not s_you["tried"]:
        total = s_me["count"] + s_you["count"]
        return {
            "type": "never_tried", "headline": f"Watchers, not yet doers: {s_me['label'].lower()}",
            "score": 75 + min(total, 50) / 2,
            "why": [
                f"{_name(s_me)} has saved {s_me['count']} {videos}; {_name(s_you)} has saved {s_you['count']}.",
                "Neither has tried it yet. Same itch, same nerves — a first go is easier as two.",
            ],
            "message": f"Between us we've saved {total} {videos} and {topic['none_yet']}. " + topic["plan"].format(place=place),
        }
    if s_me["tried"] != s_you["tried"]:
        novice, expert = (s_me, s_you) if not s_me["tried"] else (s_you, s_me)
        if novice is s_me:
            text = (f"You actually do it — I've just saved {s_me['count']} {videos}, mostly ‘{s_me['favourite']}’. "
                    f"Would you show a total beginner {topic['first_go']}?")
        else:
            text = (f"I saw you've saved {s_you['count']} {videos} but haven't tried yet. "
                    f"Want to come along to {place} and {topic['invite']}?")
        return {
            "type": "first_go_guide", "headline": "Someone to go first with",
            "score": 50 + min(novice["count"], 30) / 2,
            "why": [
                f"{_name(novice)} has saved {novice['count']} {videos} but never tried it.",
                f"{_name(expert)} already does it and saves videos like ‘{expert['favourite']}’.",
            ],
            "message": text,
        }
    return None


def _highlight(s_me, s_you):
    overlap, common = _note_overlap(s_me["note"], s_you["note"])
    line, book = s_me["label"], s_me["book"]
    if overlap >= SAME_REASON_OVERLAP:
        return {
            "type": "same_sentence_same_reason", "headline": "Same sentence, same reason",
            "score": 70 + 30 * overlap,
            "why": [
                f"Both highlighted the same sentence in {book}: “{line}”",
                f"Their margin notes overlap on: {', '.join(common)}.",
            ],
            "message": f"Same line in {book}, and we both wrote {_quoted_list(common)} in the margin. "
                       f"Was there a particular day that made that sentence land for you?",
        }
    return {
        "type": "same_sentence_different_reason", "headline": "Same sentence, different reason",
        "score": 65,
        "why": [
            f"Both highlighted the same sentence in {book}: “{line}”",
            f"{_name(s_me)}'s note: “{s_me['note']}”. {_name(s_you)}'s note: “{s_you['note']}”.",
            "They loved it for different reasons — which makes for a better first conversation.",
        ],
        "message": f"You read “{_excerpt(line)}” as “{s_you['note']}”; I read it as “{s_me['note']}”. "
                   f"Who's closer to what {s_me.get('author', 'the author')} meant?",
    }


def _pnl(s_me, s_you):
    a, b = s_me["weekly"], s_you["weekly"]
    if len(a) != len(b) or len(a) < 4:
        return None
    r = _pearson(a, b)
    if r < PNL_MIN_CORRELATION:
        return None
    combined = [x + y for x, y in zip(pnl_shape(a), pnl_shape(b))]
    worst = combined.index(min(combined)) + 1
    best = combined.index(max(combined)) + 1
    return {
        "type": "twin_charts", "headline": "Twin P&L charts",
        "score": 60 + 40 * (r - PNL_MIN_CORRELATION) / (1 - PNL_MIN_CORRELATION),
        "why": [
            f"Their last {len(a)} weeks of P&L move together (correlation {r:.2f}), even though the sizes differ.",
            f"Both took their worst hit in week {worst} and had their best week in week {best}.",
            "Amounts stay private — the agent only compared the shapes.",
        ],
        "message": f"Our last {len(a)} weeks are the same chart at different sizes — we both got hit in week {worst} "
                   f"and came back hardest in week {best}. What did you see in week {worst} that I probably saw too?",
    }


FINDERS = {"band": _band, "topic": _hobby, "quote": _highlight, "pnl": _pnl}


def _connections(me, you, consent):
    found = []
    for s_me in shared_signals(me, consent):
        for s_you in shared_signals(you, consent):
            if s_me["entity"] != s_you["entity"]:
                continue
            finder = FINDERS.get(s_me["entity"].split(":")[0])
            if not finder:
                continue
            a, b = dict(s_me, owner=me), dict(s_you, owner=you)
            conn = finder(a, b)
            if conn:
                conn["score"] = round(conn["score"], 1)
                conn["from"], conn["to"] = me, you
                conn["shared"] = {me: public_view(a), you: public_view(b)}
                found.append(conn)
    return sorted(found, key=lambda c: -c["score"])


def _person(pid):
    return {"id": pid, "name": PEOPLE[pid]["name"], "city": PEOPLE[pid]["city"]}


def introduce(me, you, consent):
    conns = _connections(me, you, consent)
    if not conns:
        return None
    return {
        "a": _person(me), "b": _person(you),
        "score": round(conns[0]["score"] + 5 * (len(conns) - 1), 1),
        "connections": conns,
    }


def introductions_for(me, consent):
    intros = [introduce(me, you, consent) for you in PEOPLE if you != me]
    return sorted([i for i in intros if i], key=lambda i: -i["score"])


def best_introductions(consent):
    intros = [introduce(a, b, consent) for a, b in combinations(PEOPLE, 2)]
    return sorted([i for i in intros if i], key=lambda i: -i["score"])
