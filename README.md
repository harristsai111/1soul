# 1soul

Prototype: introduce two people through something both of them chose to share from their apps (Spotify, YouTube, e-readers, trading P&L). The agent explains the connection and drafts a first message that could only be for those two.

```
python3 server.py 8000      # http://localhost:8000
python3 -m unittest discover -s tests
```

- `data.py` — seed people and their app signals; `entity` links the same thing across apps.
- `agent.py` — matching, explanations and first messages. Only signals both people share are read; mainstream artists are ignored; trading is compared by chart shape only, amounts never leave the server.
- `static/index.html` — UI: pick who you are, tick what you share, see who the agent would introduce and why.
