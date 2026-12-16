"""The 1soul matchmaking agent.

Finds pairs of people whose *shared* app signals point at the same thing,
explains the connection, and drafts a first message only those two could get.
Only signals both people chose to share are ever read, and raw trading
amounts never leave this module.
"""

import math
import re
from itertools import combinations

from data import APPS, BANDS, PEOPLE, SAMPLE_SHARES, TOPICS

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
    return {pid: set(SAMPLE_SHARES.get(pid, ())) for pid in PEOPLE}


def shared_signals(pid, consent):
    allowed = consent.get(pid, set())
    return [s for s in PEOPLE[pid]["signals"] if s["id"] in allowed]


def _key(text):
    return " ".join(text.casefold().split())


def spotify_replay(artist, track, plays):
    """Resolve one explicitly selected replay, without needing the user's library."""
    entity = next((k for k, band in BANDS.items() if _key(band["name"]) == _key(artist)),
                  "band:custom:" + _key(artist))
    band = BANDS.get(entity, {})
    return {
        "app": "spotify", "kind": "replay", "entity": entity,
        "label": band.get("name", artist), "track": track, "plays": plays,
        "b_side": _key(track) in {_key(t) for t in band.get("b_sides", ())},
    }


def pnl_shape(weekly):
    """Scale-free shape of a P&L series: each week as a fraction of the biggest move."""
    peak = max((abs(v) for v in weekly), default=0) or 1
    return [round(v / peak, 3) for v in weekly]


def public_view(signal, include_note=False):
    """Project only the fields a person can preview before sharing."""
    fields = {
        "replay": ("track", "plays", "b_side"),
        "saved": ("video", "venue", "audience", "count", "tried", "favourite"),
        "highlight": ("book", "author"),
        "pnl": (),
    }
    keys = ("app", "kind", "label") + fields[signal["kind"]]
    view = {k: signal[k] for k in keys if k in signal}
    view["app_name"] = APPS[signal["app"]]
    if signal["kind"] == "pnl":
        view["shape"] = pnl_shape(signal["weekly"])
    if signal["kind"] == "highlight" and include_note:
        view["note"] = signal["note"]
    if signal["entity"] in BANDS:
        view["monthly_listeners"] = BANDS[signal["entity"]]["monthly_listeners"]
    return view


def private_view(signal):
    # A demo visitor can switch profiles. Even that view never needs amounts or totals.
    return dict(public_view(signal, include_note=True), id=signal["id"])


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


def _region(pid):
    return PEOPLE[pid]["city"].split(",")[-1].strip()


def _name(signal):
    return PEOPLE[signal["owner"]]["name"]


# --- connection finders: each returns a dict or None. `s_me` belongs to the sender. ---

def _band(s_me, s_you):
    apps = {s_me["app"], s_you["app"]}
    band = BANDS.get(s_me["entity"])
    same_track = apps == {"spotify"} and _key(s_me["track"]) == _key(s_you["track"])
    # Without catalogue data, require the exact song as well as the artist.
    if not band and not same_track:
        return None
    name = band["name"] if band else s_me["label"]
    listeners = band["monthly_listeners"] if band else None
    if listeners and listeners > MAINSTREAM_LISTENERS:
        return None
    rarity = 1 - math.log10(max(listeners, 10)) / math.log10(MAINSTREAM_LISTENERS) if listeners else 0
    rare_line = f"{name} have just {listeners:,} monthly listeners." if listeners else ""

    if apps == {"spotify", "youtube"}:
        sp, yt = (s_me, s_you) if s_me["app"] == "spotify" else (s_you, s_me)
        n = yt["audience"]
        gig = f"{name} playing to {number_word(n)} people"
        if sp is s_me:
            opener = f"I've had {sp['track']} on repeat ({sp['plays']} plays). You saved {gig}."
            alt = f"After {sp['plays']} plays of {sp['track']}, I need a live version. Do they play it in your {yt['venue']} clip?"
        else:
            opener = f"I saved {gig}. You've played {sp['track']} {sp['plays']} times."
            alt = f"I'll trade you a clip from {yt['venue']} for the bit of {sp['track']} that earned {sp['plays']} plays. Deal?"
        return {
            "type": "tiny_gig", "headline": "A tiny gig", "score": 80 + 20 * rarity,
            "why": [
                rare_line,
                f"{_name(sp)} played {sp['track']} {sp['plays']} times. "
                f"{_name(yt)} saved a clip of the band playing to just {number_word(n)} people at {yt['venue']}.",
            ],
            "message": f"{opener} Shall we be numbers {number_word(n + 1)} and {number_word(n + 2)} at their next gig?",
            "alternative": alt,
        }

    if same_track:
        total = s_me["plays"] + s_you["plays"]
        b_side = s_me.get("b_side") or s_you.get("b_side")
        song = f"the B-side {s_me['track']}" if b_side else s_me["track"]
        return {
            "type": "same_track", "headline": "The same B-side on repeat" if b_side else "The same song on repeat",
            "score": 70 + 20 * rarity + (5 if b_side else 0),
            "why": ([rare_line] if rare_line else []) + [
                f"{_name(s_me)} and {_name(s_you)} have played {song} by {name} {total} times between them."
            ],
            "message": f"{s_me['plays']} plays of {s_me['track']} for me, {s_you['plays']} for you. Which bit do you wait for?",
            "alternative": f"Between us we've played {s_me['track']} {total} times. What should we put on right after it?",
        }

    if apps == {"spotify"}:
        return {
            "type": "same_band_different_song", "headline": "Same tiny band, different favourite",
            "score": 60 + 20 * rarity,
            "why": [
                rare_line,
                f"{_name(s_me)} keeps coming back to {s_me['track']}, while {_name(s_you)} swears by {s_you['track']}.",
            ],
            "message": f"I'll trade you my {s_me['plays']} plays of {s_me['track']} for your {s_you['plays']} of "
                       f"{s_you['track']}. Which bit should I listen out for?",
            "alternative": f"We've played {s_me['track']} and {s_you['track']} {s_me['plays'] + s_you['plays']} "
                           f"times between us. Which one gets the encore?",
        }

    if apps == {"youtube"}:
        same_clip = s_me["video"] == s_you["video"]
        return {
            "type": "same_clip", "headline": "The same tiny gig" if same_clip else "Watching the same band",
            "score": 65 + 20 * rarity,
            "why": [
                f"Both saved {name} on YouTube" + (f" — the same clip from {s_me['venue']}." if same_clip else "."),
                rare_line,
            ],
            "message": f"We both saved {name} at {s_me['venue']}. Were you one of the {number_word(s_me['audience'])}?" if same_clip
                       else f"You saved {name} at {s_you['venue']}, I saved them at {s_me['venue']}. Next gig, same room?",
            "alternative": f"What's the timestamp I can't miss in your {name} clip from {s_you['venue']}?",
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
            "type": "never_tried", "headline": f"A first go at {s_me['label'].lower()}",
            "score": 75 + min(total, 50) / 2,
            "why": [
                f"{_name(s_me)} has saved {s_me['count']} {videos}; {_name(s_you)} has saved {s_you['count']}.",
                "Neither has tried it yet. They could be each other's first practice partner.",
            ],
            "message": f"Between us we've saved {total} {videos} and {topic['none_yet']}. " + topic["plan"].format(place=place),
            "alternative": f"Your {s_you['count']} saved videos plus my {s_me['count']}, and we've still "
                           f"{topic['none_yet']}. Which one should we try to copy first?",
        }
    if s_me["tried"] != s_you["tried"]:
        novice, expert = (s_me, s_you) if not s_me["tried"] else (s_you, s_me)
        if novice is s_me:
            text = (f"I've saved {s_me['count']} {videos} but never tried it. "
                    f"Would you show a total beginner {topic['first_go']}?")
            alt = f"Your pick was ‘{expert['favourite']}’. Is that a good place to start after ‘{novice['favourite']}’?"
        else:
            text = (f"After {s_you['count']} {videos}, want to come along to {place} and {topic['invite']}? "
                    f"I can show you {topic['first_go']}.")
            alt = f"You saved ‘{novice['favourite']}’. Want to try it together before moving on to ‘{expert['favourite']}’?"
        return {
            "type": "first_go_guide", "headline": "Someone to go first with",
            "score": 50 + min(novice["count"], 30) / 2,
            "why": [
                f"{_name(novice)} has saved {novice['count']} {videos} but never tried it.",
                f"{_name(expert)} already does it and saves videos like ‘{expert['favourite']}’.",
            ],
            "message": text, "alternative": alt,
        }
    return None


def _highlight(s_me, s_you):
    line, book = s_me["label"], s_me["book"]
    if "note" not in s_me or "note" not in s_you:
        here, there = (PEOPLE[s["owner"]]["city"].split(",")[0] for s in (s_me, s_you))
        return {
            "type": "same_sentence", "headline": "The same line", "score": 65,
            "why": [f"Of all the lines in {book}, both stopped to highlight this one: “{line}”"],
            "message": f"One copy in {here}, another in {there}, and we both marked the same line in {book}. What made you stop there?",
            "alternative": f"Shall we find a cafe halfway between {here} and {there} and compare readings of “{_excerpt(line)}”?",
        }
    overlap, common = _note_overlap(s_me["note"], s_you["note"])
    if overlap >= SAME_REASON_OVERLAP:
        return {
            "type": "same_sentence_same_reason", "headline": "The same words in the margins",
            "score": 70 + 30 * overlap,
            "why": [
                f"Both highlighted the same sentence in {book}: “{line}”",
                f"Both used {_quoted_list(common)} in the margin.",
            ],
            "message": f"We both wrote ‘{max(common, key=len)}’ next to the same line in {book}. "
                       "Who were you thinking of when you read it?",
            "alternative": f"Same line in {book}, right down to {_quoted_list(common)} in the margin. "
                           "Did you read it as advice or a reminder?",
        }
    return {
        "type": "same_sentence_different_reason", "headline": "One line, two readings",
        "score": 65,
        "why": [
            f"Both highlighted the same sentence in {book}: “{line}”",
            f"{_name(s_me)}'s note: “{s_me['note']}”. {_name(s_you)}'s note: “{s_you['note']}”.",
        ],
        "message": f"On “{_excerpt(line)}”, I wrote “{s_me['note']}” and you wrote “{s_you['note']}”. "
                   f"Do you think {s_me.get('author', 'the author')} meant both?",
        "alternative": f"Same line in {book}, two readings. Want to make the case for “{s_you['note']}” "
                       f"while I defend “{s_me['note']}”?",
    }


def _pnl(s_me, s_you):
    a, b = s_me["shape"], s_you["shape"]
    if len(a) != len(b) or len(a) < 4:
        return None
    r = _pearson(a, b)
    if r < PNL_MIN_CORRELATION:
        return None
    low, high = a.index(min(a)), a.index(max(a))
    if b[low] == min(b) and b[high] == max(b):
        pattern = f"the same low in week {low + 1} and high in week {high + 1}"
        question = f"What was going through your head in week {low + 1}?"
    else:
        week = max(range(len(a)), key=lambda i: abs(a[i] - b[i])) + 1
        pattern = f"the biggest gap between the lines in week {week}"
        question = f"What happened on your side in week {week}?"
    return {
        "type": "twin_charts", "headline": "Twin P&L charts",
        "score": 60 + 40 * (r - PNL_MIN_CORRELATION) / (1 - PNL_MIN_CORRELATION),
        "why": [
            f"Their {len(a)}-week charts move almost in sync, with {pattern}.",
            f"The correlation is {r:.2f}. Only the shapes were compared, never the amounts.",
        ],
        "message": f"Look at our last {len(a)} weeks: {pattern}. {question}",
        "alternative": f"Our {len(a)}-week charts line up with a {r:.2f} correlation. "
                       "Want to swap notes on the weeks we nearly changed our minds, without the numbers?",
    }


FINDERS = {"band": _band, "topic": _hobby, "quote": _highlight, "pnl": _pnl}


def _connections(me, you, consent, replays):
    def selected(pid):
        signals = shared_signals(pid, consent)
        if pid in replays:
            signals.append(replays[pid])
        return signals

    found = {}
    theirs = selected(you)
    for s_me in selected(me):
        for s_you in theirs:
            entity = s_me["entity"]
            if entity != s_you["entity"]:
                continue
            finder = FINDERS.get(entity.split(":")[0])
            if not finder:
                continue
            notes = (s_me["kind"] == "highlight" and
                     s_me["id"] + "-note" in consent[me] and s_you["id"] + "-note" in consent[you])
            a, b = public_view(s_me, notes), public_view(s_you, notes)
            conn = finder(dict(a, owner=me, entity=entity), dict(b, owner=you, entity=entity))
            # Two songs by one artist aren't two independent reasons to meet.
            if conn and (entity not in found or conn["score"] > found[entity]["score"]):
                conn["score"] = round(conn["score"], 1)
                conn["from"], conn["to"] = me, you
                conn["shared"] = {me: a, you: b}
                found[entity] = conn
    return sorted(found.values(), key=lambda c: -c["score"])


def _story(connections):
    """Write one pitch for the pair, using only the evidence that survived consent."""
    by_type = {c["type"]: c for c in reversed(connections)}
    song = by_type.get("same_track")
    quote = next((c for c in connections if c["type"].startswith("same_sentence")), None)
    if song and quote:
        left, right = song["shared"].values()
        a, b = quote["shared"].values()
        track, book = left["track"], a["book"]
        total = left["plays"] + right["plays"]
        _, common = _note_overlap(a.get("note", ""), b.get("note", ""))
        why = f"They've played {track} {total} times between them. "
        if left.get("b_side") and left.get("monthly_listeners"):
            why += f"It's a B-side by a band with just {left['monthly_listeners']:,} monthly listeners. "
        why += (f"Both wrote “{max(common, key=len)}” beside the same line in {book}." if common
                else f"They even highlighted the same line in {book}.")
        draft = f"Want to put {track} on for play {total + 1} while we reread that line in {book}?"
        if "kindness" in common:
            draft = (f"Does buying you tea for play {total + 1} of {track} count as the "
                     f"“kindness” we both wrote about in {book}?")
        return why, [
            draft,
            f"If {book} had a soundtrack, would {track} be the first song? With {total} plays between us, I think we get a vote.",
        ]

    gig, guide = by_type.get("tiny_gig"), by_type.get("first_go_guide")
    if gig and guide:
        replay = next(s for s in gig["shared"].values() if s["kind"] == "replay")
        track = replay["track"]
        mentor, learner = sorted(guide["shared"], key=lambda pid: not guide["shared"][pid]["tried"])
        activity = guide["shared"][mentor]["label"].lower()
        why = (f"They found {replay['label']} separately: a tiny live set and {replay['plays']} plays of {track}. "
               f"{guide['why'][0]} {PEOPLE[mentor]['name']} could show {PEOPLE[learner]['name']} how.")
        if activity == "sourdough":
            draft = f"How many plays of {track} do you think it takes for a sourdough loaf to rise? Let's find out."
        else:
            draft = f"Want to try a first {activity} session with {track} as our soundtrack?"
        return why, [
            draft,
            f"If we put {track} on repeat for a first {activity} lesson, what should we play next?",
        ]

    lead = connections[0]
    return " ".join(lead["why"]), [lead["message"], lead["alternative"]]


def _person(pid):
    return {"id": pid, "name": PEOPLE[pid]["name"], "city": PEOPLE[pid]["city"]}


def introduce(me, you, consent, replays=None):
    conns = _connections(me, you, consent, replays or {})
    if not conns:
        return None
    reason, messages = _story(conns)
    return {
        "a": _person(me), "b": _person(you),
        "score": min(100, round(conns[0]["score"] + 10 * (len(conns) - 1), 1)),
        "reason": reason, "messages": messages, "connections": conns,
    }


def introductions_for(me, consent, replays=None):
    intros = [introduce(me, you, consent, replays) for you in PEOPLE if you != me]
    return sorted([i for i in intros if i], key=lambda i: -i["score"])


def best_introductions(consent, replays=None):
    intros = [introduce(a, b, consent, replays) for a, b in combinations(PEOPLE, 2)]
    return sorted([i for i in intros if i], key=lambda i: -i["score"])
