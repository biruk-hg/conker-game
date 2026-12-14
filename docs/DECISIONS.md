# Decision log

Why the code looks the way it does. Each entry says what was decided, why, and what else was considered. Newest at the bottom.

Entries marked **[confirm]** are guesses about your rules. They are also listed at the end of [RULES.md](RULES.md).

## D1. The engine is plain Python with no web code in it

```
   browser  <-->  web server  <-->  ENGINE (rules only)
                                      no network, no database, no screen
```

- **Decision:** everything in `src/conker/` only knows the rules. It never touches the network, a database or the screen.
- **Why:** rules are the part that must be exactly right, and they are easiest to test when nothing else is mixed in. The same engine can later serve the web server, the computer opponent and the tests.
- **Considered:** writing the rules inside the web server. That makes every rule test need a running server, which is slow and fragile.

## D2. Tests come first, and the history shows it

- **Decision:** for each feature there are two commits. A `test:` commit with tests that fail, then a `feat:` commit that makes them pass.
- **Why:** a test that has never failed has not proved anything. Writing it first forces me to decide what "correct" means before I write the code.
- **How to see it:** `git log --oneline` and look for the `test:` then `feat:` pairs.

## D3. Three modules, each answering one question

```
 cards.py   "What is a card, and what does a deck hold?"
    |
 melds.py   "Is this group of cards a legal run or four of a kind? What is it worth?"
    |
 game.py    "Whose turn is it, and is this move allowed?"
```

- **Decision:** each file only depends on the ones above it. `cards.py` knows nothing about melds. `melds.py` knows nothing about turns.
- **Why:** when a rule is wrong you know which file to open.
