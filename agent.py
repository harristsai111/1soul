"""The 1soul matchmaking agent.

Finds pairs of people whose *shared* app signals point at the same thing,
explains the connection, and drafts a first message only those two could get.
Only signals both people chose to share are ever read, and raw trading
amounts never leave this module.
"""

import math
import re
from itertools import combinations

from data import APPS, PEOPLE

MAINSTREAM_LISTENERS = 100_000
PNL_MIN_CORRELATION = 0.9
GYMS = {"London": "The Arch Climbing Wall in Bermondsey"}

_NUMBER_WORDS = ("zero one two three four five six seven eight nine ten eleven twelve "
                 "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty").split()
_STOPWORDS = set("a an the is are of to for not and or it its in on at be but this that "
                 "i you we my your our real".split())


def number_word(n):
    return _NUMBER_WORDS[n] if 0 <= n < len(_NUMBER_WORDS) else str(n)


def ordinal_word(n):
    word = number_word(n)
    if word == str(n):
        return f"{n}th"
    for base, ordinal in (("one", "first"), ("two", "second"), ("three", "third"),
                          ("five", "fifth"), ("eight", "eighth"), ("nine", "ninth"),
                          ("twelve", "twelfth"), ("twenty", "twentieth")):
        if word.endswith(base):
            return word[: -len(base)] + ordinal
    return word + "th"


def default_consent():
    return {pid: {s["id"] for s in p["signals"]} for pid, p in PEOPLE.items()}


def shared_signals(pid, consent):
    allowed = consent.get(pid, set())
    return [s for s in PEOPLE[pid]["signals"] if s["id"] in allowed]


def pnl_shape(weekly):
    """Scale-free shape of a P&L series: each week as a fraction of the biggest move."""
    peak = max(abs(v) for v in weekly) or 1
    return [round(v / peak, 3) for v in weekly]


def public_view(signal):
    """What the other person (and the UI) may see of a shared signal."""
    view = {k: v for k, v in signal.items() if k not in ("weekly",)}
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
    return len(wa & wb) / len(wa | wb) if wa | wb else 0.0, sorted(wa & wb)


def _quoted_list(words):
    quoted = [f"‘{w}’" for w in words]
    return quoted[0] if len(quoted) == 1 else ", ".join(quoted[:-1]) + " and " + quoted[-1]


def _city_region(pid):
    return PEOPLE[pid]["city"].split(",")[-1].strip()


# --- connection finders: each returns a dict or None. `me` is the sender. ---

def _band(me, you, s_me, s_you):
    listeners = min(s.get("monthly_listeners", 0) for s in (s_me, s_you)
                    if "monthly_listeners" in s) if any(
        "monthly_listeners" in s for s in (s_me, s_you)) else 0
    if listeners > MAINSTREAM_LISTENERS:
        return None
    band = s_me["label"]
    rarity = 1 - math.log10(max(listeners, 10)) / math.log10(MAINSTREAM_LISTENERS)
    apps = {s_me["app"], s_you["app"]}

    if apps == {"spotify", "youtube"}:
        sp, yt = (s_me, s_you) if s_me["app"] == "spotify" else (s_you, s_me)
        n = yt["audience"]
        me_is_listener = sp is s_me
        mine = (f"I've had {sp['track']} on repeat ({sp['plays']} plays)" if me_is_listener
                else f"I saved {band} playing to {number_word(n)} people at {yt['venue']}")
        yours = (f"you saved them playing to {number_word(n)} people at {yt['venue']}" if me_is_listener
                 else f"you've played {sp['track']} {sp['plays']} times")
        mine = mine[0].upper() + mine[1:]
        return {
            "type": "tiny_gig",
            "headline": "A tiny gig",
            "score": 80 + 20 * rarity,
            "why": [
                f"{PEOPLE[sp['owner']]['name']} has played {sp['track']} by {band} {sp['plays']} times on Spotify.",
                f"{PEOPLE[yt['owner']]['name']} saved a YouTube clip of {band} playing to {number_word(n)} people at {yt['venue']}.",
                f"{band} has only {listeners:,} monthly listeners, so this isn't a coincidence of taste — it's a scene of two.",
            ],
            "message": f"{mine}, and {yours}. Shall we be numbers {number_word(n + 1)} and {number_word(n + 2)} at their next gig?",
        }

    if apps == {"spotify"} and s_me.get("track") == s_you.get("track"):
        total = s_me["plays"] + s_you["plays"]
        return {
            "type": "same_b_side",
            "headline": "The same B-side on repeat",
            "score": 70 + 20 * rarity,
            "why": [
                f"Both keep replaying {s_me['track']}{' — a B-side —' if s_me.get('b_side') else ''} by {band} ({s_me['plays']} and {s_you['plays']} plays).",
                f"{band} has {listeners:,} monthly listeners; very few of them pick the B-side.",
            ],
            "message": f"{s_me['plays']} plays of {s_me['track']} for me, {s_you['plays']} for you — {total} between us. "
                       f"Is it the bridge, or the bit where the kettle actually whistles?",
        }
    return None


def _aspiration(me, you, s_me, s_you):
    topic = s_me["label"].lower()
    total = s_me["count"] + s_you["count"]
    place = GYMS.get(_city_region(me), "a beginners' wall near you")
    if not s_me["tried"] and not s_you["tried"]:
        return {
            "type": "never_tried",
            "headline": "Watchers, not yet climbers",
            "score": 75 + min(total, 50) / 2,
            "why": [
                f"{PEOPLE[me]['name']} has saved {s_me['count']} {topic} videos; {PEOPLE[you]['name']} has saved {s_you['count']}.",
                "Neither has ever been to a wall. Same itch, same nerves — a first session is easier as two.",
            ],
            "message": f"Between us we've saved {total} {topic} videos and climbed zero walls. "
                       f"Beginners' session at {place} this Saturday? You watch my feet, I'll watch yours.",
        }
    if s_me["tried"] != s_you["tried"]:
        novice, climber = (s_me, s_you) if not s_me["tried"] else (s_you, s_me)
        if novice is s_me:
            text = (f"You've actually climbed — I've just saved {s_me['count']} videos, mostly '{s_me['favourite']}'. "
                    f"Would you show a total beginner what a first problem feels like?")
        else:
            text = (f"I saw you've saved {s_you['count']} {topic} videos but haven't tried it yet. "
                    f"I'm going to {place} on Saturday — want to come and try your first one?")
        return {
            "type": "first_climb_guide",
            "headline": "Someone to go first with",
            "score": 50 + min(novice["count"], 30) / 2,
            "why": [
                f"{PEOPLE[novice['owner']]['name']} has saved {novice['count']} {topic} videos but never tried it.",
                f"{PEOPLE[climber['owner']]['name']} already climbs and saves videos like '{climber['favourite']}'.",
            ],
            "message": text,
        }
    return None


def _highlight(me, you, s_me, s_you):
    overlap, common = _note_overlap(s_me["note"], s_you["note"])
    line = s_me["label"]
    if overlap >= 0.3:
        return {
            "type": "same_sentence_same_reason",
            "headline": "Same sentence, same reason",
            "score": 70 + 30 * overlap,
            "why": [
                f"Both highlighted the same sentence in {s_me['book']}: “{line}”",
                f"Their margin notes overlap on: {', '.join(common)}.",
            ],
            "message": f"Same line in {s_me['book']}, and we both wrote {_quoted_list(common)} in the margin. "
                       f"Was there a particular day that made that sentence land for you?",
        }
    return {
        "type": "same_sentence_different_reason",
        "headline": "Same sentence, different reason",
        "score": 65,
        "why": [
            f"Both highlighted the same sentence in {s_me['book']}: “{line}”",
            f"{PEOPLE[me]['name']}'s note: “{s_me['note']}”. {PEOPLE[you]['name']}'s note: “{s_you['note']}”.",
            "They loved it for different reasons — which makes for a better first conversation.",
        ],
        "message": f"You read “make life less difficult to each other” as “{s_you['note']}”; I read it as "
                   f"“{s_me['note']}”. Which of us would George Eliot side with?",
    }


def _pnl(me, you, s_me, s_you):
    a, b = s_me["weekly"], s_you["weekly"]
    if len(a) != len(b):
        return None
    r = _pearson(a, b)
    if r < PNL_MIN_CORRELATION:
        return None
    worst = min(range(len(a)), key=lambda i: a[i] + b[i] * (max(map(abs, a)) / max(map(abs, b))))
    sa, sb = pnl_shape(a), pnl_shape(b)
    best = max(range(len(a)), key=lambda i: sa[i] + sb[i])
    return {
        "type": "twin_charts",
        "headline": "Twin P&L charts",
        "score": 60 + 40 * (r - PNL_MIN_CORRELATION) / (1 - PNL_MIN_CORRELATION),
        "why": [
            f"Their last {len(a)} weeks of P&L move together (correlation {r:.2f}) at completely different scales.",
            f"Both took their worst hit in week {worst + 1} and their best week was week {best + 1}.",
            "Amounts stay private — the agent only compared the shapes.",
        ],
        "message": f"Our last {len(a)} weeks are the same chart at different sizes — we both got hit in week {worst + 1} "
                   f"and came back hardest in week {best + 1}. What did you see in week {worst + 1} that I probably saw too?",
    }


FINDERS = {
    "band": _band,
    "topic": _aspiration,
    "quote": _highlight,
    "pnl": _pnl,
}


def _connections(me, you, consent):
    found = []
    mine = shared_signals(me, consent)
    yours = shared_signals(you, consent)
    for s_me in mine:
        for s_you in yours:
            if s_me["entity"] != s_you["entity"]:
                continue
            finder = FINDERS[s_me["entity"].split(":")[0]]
            conn = finder(me, you, dict(s_me, owner=me), dict(s_you, owner=you))
            if conn:
                conn["score"] = round(conn["score"], 1)
                conn["from"], conn["to"] = me, you
                conn["shared"] = {me: public_view(s_me), you: public_view(s_you)}
                found.append(conn)
    return sorted(found, key=lambda c: -c["score"])


def introduce(me, you, consent):
    conns = _connections(me, you, consent)
    if not conns:
        return None
    score = conns[0]["score"] + 5 * (len(conns) - 1)
    return {
        "a": {"id": me, "name": PEOPLE[me]["name"], "city": PEOPLE[me]["city"]},
        "b": {"id": you, "name": PEOPLE[you]["name"], "city": PEOPLE[you]["city"]},
        "score": round(score, 1),
        "connections": conns,
    }


def introductions_for(me, consent):
    intros = [introduce(me, you, consent) for you in PEOPLE if you != me]
    return sorted([i for i in intros if i], key=lambda i: -i["score"])


def best_introductions(consent):
    intros = [introduce(a, b, consent) for a, b in combinations(PEOPLE, 2)]
    return sorted([i for i in intros if i], key=lambda i: -i["score"])
