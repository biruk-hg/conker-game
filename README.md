# ኮንከር (Conker)

A family card game, rebuilt as a web app you can play in a browser against the computer.

The rules live in exactly one place: a pure-Python engine with no web code, no database code and
no screen code in it. Everything built on top — the server, the browser, the computer opponent —
asks that engine whenever a rule is in question.

![The table](docs/screens/table.jpg)

## Play it

**Live:** _add your deployed URL here once it is up_

**On your own machine:**

```bash
git clone https://github.com/biruk-hg/conker-game
cd conker-game
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn conker.web.api:app --reload
```

Then open <http://127.0.0.1:8000>.

## Watch the computer play itself

```bash
python3 -m conker.simulate --players 3 --seed 7
```

Every move, in order, in English:

```
--- Turn 103: Cy (13 cards, not down) ---
Cy takes 9S from the discard pile and goes down: run [5S 6S 7S 8S 9S 10S] worth 45
Cy adds 3D to a meld on the table, now run [3D 4D 5D 6D JK(as 7D)] worth 18
Cy discards 7C
```

Pass the same `--seed` to replay a game exactly. A full game is saved in
[docs/SAMPLE_GAME.txt](docs/SAMPLE_GAME.txt).

## The rules, briefly

A **run** is three or more cards of one suit in a row (5♦ 6♦ 7♦). The ace sits at either end but
a run never wraps round from king to ace. **Four of a kind** is one rank in all four suits.

**Going down** is your first time laying melds, and they must be worth **41 points or more**
together. Royals are 10. The ace is 11 in a four of a kind or at the top of a run, otherwise 1.
A joker is worth nothing and can never be discarded.

Each turn you take a card, play what you like, then discard. Before going down you may take the
discard only if taking it lets you go down that same turn. To win, get rid of every card and
finish by discarding — your last card goes to the pile, never to the table.

The full rules, written out precisely, are in [docs/RULES.md](docs/RULES.md).

## How it is put together

```
   browser                 server                      engine
   ───────                 ──────                      ──────
   app.js   ───HTTP────▶   api.py    ───calls────▶     game.py    turns and moves
   draws the table         checks every rule,          melds.py   what is legal, what it is worth
   and sends moves         owns the game               cards.py   cards and decks
                                                       bots.py    the computer player
                           view.py ◀── what one seat is allowed to see
```

Two decisions shape the whole thing:

**The browser does not know the rules.** To show *"you have 30 of the 41 points you need"* it
posts the melds to the server and prints the answer. There is no second copy of the scoring in
JavaScript, so the two can never drift apart.

**The server sends each player only what they may see.** Your own hand card by card, the table in
full, everybody else as a number. A test walks the entire payload looking for card ids and fails
if any of them belongs to somebody else's hand — otherwise you could read the other hands out of
the browser's network tab.

<p align="center">
  <img src="docs/screens/phone.jpg" width="300" alt="The table on a phone">
</p>

## Tests

```bash
python3 -m pytest
```

182 tests. The ones that earn their keep:

| Test | What it protects |
| --- | --- |
| `test_simulation.py` | Plays hundreds of random games and checks after every single turn that no card has vanished, appeared twice, or turned into a different card |
| `test_view.py` | Fails if a payload sent to one player contains a card from another player's hand |
| `test_melds.py`, `test_going_down.py`, `test_table_play.py` | Each rule, one at a time, including that a refused move leaves the game exactly as it was |
| `test_api.py` | Illegal moves come back as a 400 and change nothing; old games are forgotten; security headers are present |

## Deploying it

The repository carries a `Dockerfile` and a `render.yaml`, so a free host can run it with no
configuration:

1. Push to GitHub.
2. On [Render](https://render.com), choose **New → Blueprint** and point it at this repository.
3. Render reads `render.yaml`, builds the image and gives you a URL.

Any host that takes a Dockerfile works the same way. The app reads `PORT` from the environment,
serves a `/healthz` for the host to poll, runs as a non-root user, and sends a content security
policy that stops the page loading anything from anywhere else.

## Project layout

| Path | What lives there |
| --- | --- |
| `src/conker/cards.py` | Cards and decks |
| `src/conker/melds.py` | Runs and fours of a kind: what is legal and what it is worth |
| `src/conker/game.py` | Turns and moves: deal, draw, go down, extend, swap jokers, discard, win |
| `src/conker/bots.py` | A simple computer player |
| `src/conker/simulate.py` | Plays a whole game and narrates it |
| `src/conker/view.py` | What one player is allowed to see |
| `src/conker/web/api.py` | The HTTP server |
| `src/conker/web/static/` | The browser: `index.html`, `style.css`, `app.js` |
| `tests/` | One file per topic |
| `docs/RULES.md` | The rules, written down precisely |
| `docs/DECISIONS.md` | Why the code looks the way it does |
| `docs/GIT_TOUR.md` | How to read this repository's history |
| `docs/SAMPLE_GAME.txt` | One full game, printed by the simulator |
| `blog/` | Short entries written as the project went along |
| `src/hello.py` | The first thing that ran, in week 1 |

## Roadmap

1. Phase 0 — repository, tooling, the rules written down · **done**
2. Phase 1 — rules engine, tests, simulator · **done**
3. Phase 2 — web server, browser front end, deployment · **done**
4. Phase 3 — real multiplayer: rooms, several people at once, a database
5. Phase 4 — a computer opponent that plays well; accounts and hardening
6. Phase 5 — automated checks on every push, a recorded demo

## License

MIT. See [LICENSE](LICENSE).
