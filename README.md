# ኮንከር (Conker)

A family card game, rebuilt as a multiplayer web app. The game engine (the rules, in pure Python) comes first. A web backend, a database and a browser front end come after it.

## Status

Phase 1 is done: the rules engine is built and tested (152 tests), and a simulator plays whole games so you can read what happened move by move. There is no web interface yet.

## How to play

The full rules are in [docs/RULES.md](docs/RULES.md).

## Watch a game

The computer can play a whole game against itself and write down every move:

```bash
python3 -m conker.simulate --players 3 --seed 7
```

Pass the same `--seed` to replay the same game, or leave it out for a new one.
A saved example is in [docs/SAMPLE_GAME.txt](docs/SAMPLE_GAME.txt); it reads like this:

```
--- Turn 103: Cy (13 cards, not down) ---
Cy takes 9S from the discard pile and goes down: run [5S 6S 7S 8S 9S 10S] worth 45
Cy adds 3D to a meld on the table, now run [3D 4D 5D 6D JK(as 7D)] worth 18
Cy discards 7C
```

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
| `src/conker/bots.py` | A simple computer player |
| `src/conker/simulate.py` | Plays a whole game and narrates it |
| `tests/` | Automated tests, one file per topic, plus a random-game simulation |
| `docs/RULES.md` | The rules of the game, written down precisely |
| `docs/DECISIONS.md` | Why the code looks the way it does |
| `docs/SAMPLE_GAME.txt` | One full game, printed by the simulator |
| `docs/GIT_TOUR.md` | How to read this repository's history |
| `blog/` | Short entries written as the project goes along |
| `src/hello.py` | The first thing that ran, from week 1 |

## Roadmap

1. Phase 0: repository, tooling, rules spec
2. Phase 1: rules engine with tests (done)
3. Phase 2: web backend, live multiplayer, database
4. Phase 3: browser front end
5. Phase 4: security hardening, computer opponent
6. Phase 5: free hosting, automated checks, demo

## License

MIT
