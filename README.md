# 1soul · Matchmaker Agent

**[Watch the video demo (1:57)](https://harristsai111.github.io/1soul/)** · [Download MP4](https://raw.githubusercontent.com/harristsai111/1soul/main/docs/demo/play-152.mp4) · [Sample Spotify export](docs/StreamingHistory0.json)

**I'd introduce Maya to Ada.** They've played the same B-side 151 times between them. They also highlighted the same sentence in *Middlemarch*. Both wrote "kindness" in the margin.

> Does buying you tea for play 152 of Cold Kettle count as the "kindness" we both wrote about in Middlemarch?

[![Watch Play 152: Maya's sharing choices, the evidence for introducing her to Ada and the suggested first message](docs/preview.webp)](https://harristsai111.github.io/1soul/)

## Run locally

Python 3.10+ is enough. No dependency install, API keys or app logins. Fonts and illustrations are bundled.

```sh
python server.py 8000
```

Open [127.0.0.1:8000](http://127.0.0.1:8000). On a phone-sized screen, open **What you share** to see the switches.

## Try it in two minutes

1. **Check the evidence.** Open the app badges next to **Why this match**. The 87 and 64 plays, highlighted sentence and two notes come from separate choices.
2. **Change Ada's mind.** Switch profiles in the top right. As Ada, uncheck **Include my note**. Both the explanation and the opener lose "kindness". Turn off the highlight: the B-side remains. Turn off the song too: no introduction.
3. **Bring in a song.** Switch to Sam, **Clear all**, then **Add a Spotify song**. Pick `docs/StreamingHistory0.json` and choose *Cold Kettle*. Only after **Share this song** does Sam meet Tom, who saved a YouTube clip of that band playing to twelve people.
4. **Compare two introductions.** Switch to Jonas. With Priya, it's 40 saved bouldering videos and no first climb. With Elena, it's the same low and high on two independently scaled P&L charts. Try **Another idea**, **Edit** and **Copy message**. No message is sent.

**Reset demo** restores the eight fictional profiles. **All pairs** lets you inspect every current match.

## How it works

The local agent is deterministic, not an LLM. [The matcher](agent.py) filters each side's selected items before connecting them. It resolves a limited catalogue of artists across apps, ignores known mainstream hits, compares note vocabulary only with both readers' permission, and requires a Pearson correlation of at least 0.90 for chart shapes. The best piece of evidence sets the base rank; a second independent entity adds 10 points, capped at 100. The rank isn't a probability.

Each pair gets a reason, inspectable sources and two draft options. For a shared song and sentence the agent combines both into one invitation. A change to either profile rebuilds the draft from the remaining evidence.

## Data boundaries

- The [Spotify picker](static/spotify.js) reads one standard `StreamingHistory*.json` or extended `Streaming_History_Audio*.json` array in the browser. A play counts at 30 seconds; a song needs at least two plays. You can also enter one replay manually.
- Only the selected artist, title and play count per profile are sent to the local matcher. They stay in page memory, not on disk. Turn the added song off, reload, or reset to clear it. Two profiles can match on an unknown artist if they pick the same song.
- YouTube, e-reader and trading data are [fictional fixtures](data.py), not connected accounts. Only normalized shapes reach chart matching and the UI. Neither weekly amounts nor totals appear in the API.
- This is a single-browser sandbox, not a multi-user service. People can switch between all demo roles. The [server](server.py) stores fictional selections in a browser-session cookie, not shared process state. Use one tab for the walkthrough. The app is not an identity or access-control system.

## Checks

```sh
python -m unittest discover -s tests
node --test tests/spotify.test.mjs   # optional: Node 22.12+ for the import parser
```

## Credits

Typeset in [DM Sans](static/fonts/dmsans-OFL.txt) and [Fraunces](static/fonts/fraunces-OFL.txt). Illustrative portraits from [Unsplash](https://unsplash.com/license): [Maya](https://images.unsplash.com/photo-1520813792240-56fc4a3765a7), [Ada](https://images.unsplash.com/photo-1494790108377-be9c29b29330), [Jonas](https://images.unsplash.com/photo-1531384441138-2736e62e0919), [Elena](https://images.unsplash.com/photo-1508214751196-bcfd4ca60f91), [Tom](https://images.unsplash.com/photo-1527980965255-d3b416303d12), [Noor](https://images.unsplash.com/photo-1531123897727-8f129e1688ce), [Sam](https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d), [Priya](https://images.unsplash.com/photo-1488426862026-3ee34a7d66df). The names, choices and stories are fictional.
