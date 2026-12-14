# ኮንከር (Conker)

A family card game, rebuilt as a multiplayer web app. The game engine (the rules, in pure Python) comes first. A web backend, a database and a browser front end come after it.

## Status

Phase 1 is done: the rules engine is built and tested (141 tests, plus a simulation that plays hundreds of random games). There is no web interface yet.

## How to play

The full rules are in [docs/RULES.md](docs/RULES.md).

## Run it locally

```bash
git clone <your-repo-url>
cd conker-game
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 -m pytest
```

You should see every test pass.

## Using the engine

```python
import random
from conker.game import Game

game = Game.new(3, names=["Abe", "Beth", "Chi"], rng=random.Random(42))

starter = game.current
card = next(c for c in game.players[starter].hand if not c.is_joker)
game.discard(starter, card)           # the starter's opening discard
game.draw_from_deck(game.current)     # the next player draws
print(game.phase)                     # Phase.ACTION
```

Every move is a method on `Game`. A move that breaks a rule raises `IllegalMove` and leaves the game exactly as it was.

## Project layout

| Path | What lives there |
| --- | --- |
| `src/conker/cards.py` | Cards and decks |
| `src/conker/melds.py` | Runs and fours of a kind: what is legal and what it is worth |
| `src/conker/game.py` | Turns and moves: deal, draw, go down, extend, swap jokers, discard, win |
| `tests/` | Automated tests, one file per topic, plus a random-game simulation |
| `docs/RULES.md` | The rules of the game, written down precisely |
| `docs/DECISIONS.md` | Why the code looks the way it does (26 decisions) |
| `docs/GIT_TOUR.md` | How to read this repository's history |

## Roadmap

1. Phase 0: repository, tooling, rules spec
2. Phase 1: rules engine with tests (done)
3. Phase 2: web backend, live multiplayer, database
4. Phase 3: browser front end
5. Phase 4: security hardening, computer opponent
6. Phase 5: free hosting, automated checks, demo

## License

MIT
