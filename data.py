"""Seed community for the 1soul prototype.

Each signal is something a person's app knows about them. SAMPLE_SHARES
records the fictional members' choices; a new signal starts private.
`entity` links signals across apps (a band on Spotify == the same band on YouTube).
"""

PEOPLE = {
    "maya": {
        "name": "Maya", "city": "Hackney, London",
        "signals": [
            {"id": "maya-sp-1", "app": "spotify", "kind": "replay",
             "entity": "band:lantern-hours", "label": "The Lantern Hours",
             "track": "Cold Kettle", "b_side": True, "plays": 87},
            {"id": "maya-sp-2", "app": "spotify", "kind": "replay",
             "entity": "band:taylor-swift", "label": "Taylor Swift",
             "track": "Cruel Summer", "plays": 40},
            {"id": "maya-er-1", "app": "ereader", "kind": "highlight",
             "entity": "quote:middlemarch-difficult", "book": "Middlemarch", "author": "George Eliot",
             "label": "What do we live for, if it is not to make life less difficult to each other?",
             "note": "kindness is daily work, not a grand gesture"},
        ],
    },
    "tom": {
        "name": "Tom", "city": "Dalston, London",
        "signals": [
            {"id": "tom-yt-1", "app": "youtube", "kind": "saved",
             "entity": "band:lantern-hours", "label": "The Lantern Hours",
             "video": "The Lantern Hours – live at The Fiddler's Elbow", "audience": 12,
             "venue": "The Fiddler's Elbow"},
            {"id": "tom-yt-2", "app": "youtube", "kind": "saved",
             "entity": "topic:sourdough", "label": "Sourdough",
             "count": 6, "tried": True, "favourite": "Ear, crumb and the perfect bake"},
        ],
    },
    "priya": {
        "name": "Priya", "city": "Bermondsey, London",
        "signals": [
            {"id": "priya-yt-1", "app": "youtube", "kind": "saved",
             "entity": "topic:bouldering", "label": "Bouldering",
             "count": 23, "tried": False, "favourite": "Magnus Midtbø tries a V10"},
            {"id": "priya-sp-1", "app": "spotify", "kind": "replay",
             "entity": "band:taylor-swift", "label": "Taylor Swift",
             "track": "Cruel Summer", "plays": 55},
        ],
    },
    "jonas": {
        "name": "Jonas", "city": "Peckham, London",
        "signals": [
            {"id": "jonas-yt-1", "app": "youtube", "kind": "saved",
             "entity": "topic:bouldering", "label": "Bouldering",
             "count": 17, "tried": False, "favourite": "Your first V3: footwork basics"},
            {"id": "jonas-pl-1", "app": "trading", "kind": "pnl",
             "entity": "pnl:weekly", "label": "Weekly P&L (12 weeks)",
             "weekly": [120, 340, -80, 210, 450, -390, -720, 160, 610, 280, -60, 390]},
        ],
    },
    "elena": {
        "name": "Elena", "city": "Islington, London",
        "signals": [
            {"id": "elena-pl-1", "app": "trading", "kind": "pnl",
             "entity": "pnl:weekly", "label": "Weekly P&L (12 weeks)",
             "weekly": [1900, 2800, -1600, 2900, 3800, -2300, -7400, 600, 6900, 1700, 400, 3200]},
            {"id": "elena-er-1", "app": "ereader", "kind": "highlight",
             "entity": "quote:middlemarch-difficult", "book": "Middlemarch", "author": "George Eliot",
             "label": "What do we live for, if it is not to make life less difficult to each other?",
             "note": "the point of money is buying time for people you love"},
        ],
    },
    "sam": {
        "name": "Sam", "city": "Clapham, London",
        "signals": [
            {"id": "sam-pl-1", "app": "trading", "kind": "pnl",
             "entity": "pnl:weekly", "label": "Weekly P&L (12 weeks)",
             "weekly": [-300, 100, 500, -200, -100, 600, 300, -700, 200, -400, 800, 0]},
            {"id": "sam-yt-1", "app": "youtube", "kind": "saved",
             "entity": "topic:bouldering", "label": "Bouldering",
             "count": 4, "tried": True, "favourite": "Font 6a highball"},
        ],
    },
    "ada": {
        "name": "Ada", "city": "Walthamstow, London",
        "signals": [
            {"id": "ada-er-1", "app": "ereader", "kind": "highlight",
             "entity": "quote:middlemarch-difficult", "book": "Middlemarch", "author": "George Eliot",
             "label": "What do we live for, if it is not to make life less difficult to each other?",
             "note": "small daily kindness is the real work"},
            {"id": "ada-sp-1", "app": "spotify", "kind": "replay",
             "entity": "band:lantern-hours", "label": "The Lantern Hours",
             "track": "Cold Kettle", "b_side": True, "plays": 64},
        ],
    },
    "noor": {
        "name": "Noor", "city": "Stoke Newington, London",
        "signals": [
            {"id": "noor-yt-1", "app": "youtube", "kind": "saved",
             "entity": "topic:sourdough", "label": "Sourdough",
             "count": 14, "tried": False, "favourite": "Your first starter, day by day"},
            {"id": "noor-sp-1", "app": "spotify", "kind": "replay",
             "entity": "band:lantern-hours", "label": "The Lantern Hours",
             "track": "Harbour Lights", "plays": 52},
        ],
    },
}

SAMPLE_SHARES = {
    "maya": ("maya-sp-1", "maya-er-1", "maya-er-1-note"),
    "tom": ("tom-yt-1", "tom-yt-2"),
    "priya": ("priya-yt-1", "priya-sp-1"),
    "jonas": ("jonas-yt-1", "jonas-pl-1"),
    "elena": ("elena-pl-1", "elena-er-1", "elena-er-1-note"),
    "sam": ("sam-yt-1", "sam-pl-1"),
    "ada": ("ada-er-1", "ada-er-1-note", "ada-sp-1"),
    "noor": ("noor-yt-1", "noor-sp-1"),
}

BANDS = {
    "band:lantern-hours": {"name": "The Lantern Hours", "monthly_listeners": 412,
                           "b_sides": ("Cold Kettle",)},
    "band:taylor-swift": {"name": "Taylor Swift", "monthly_listeners": 95_000_000},
}

# How the agent talks about a hobby people watch but may not have tried yet.
TOPICS = {
    "topic:bouldering": {
        "videos": "bouldering videos", "none_yet": "climbed zero walls",
        "places": {"London": "The Arch Climbing Wall in Bermondsey"},
        "plan": "Want to make it one wall at {place} on Saturday?",
        "first_go": "what a first problem feels like", "invite": "try your first problem",
    },
    "topic:sourdough": {
        "videos": "sourdough videos", "none_yet": "baked zero loaves",
        "places": {"London": "the Sunday bread class at E5 Bakehouse"},
        "plan": "Split a starter and compare loaves in a week? Or go to {place} together?",
        "first_go": "how to keep a starter alive", "invite": "bake your first loaf",
    },
}

APPS = {
    "spotify": "Spotify",
    "youtube": "YouTube",
    "ereader": "E-reader",
    "trading": "Trading P&L",
}
