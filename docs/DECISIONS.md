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

## D4. Every card has its own id

- **Decision:** a `Card` is `(id, rank, suit)`, and the id is unique across the whole game.
- **Why:** with 2 decks there are two 7 of hearts. If cards were only `(rank, suit)`, the engine could not tell which physical card you mean, and "remove this card from the hand" would be ambiguous. The web page will also send card ids, not names.
- **Considered:** counting copies (`7H x2`). That works for hands but gets awkward on the table.

## D5. Always exactly 2 jokers, and one deck per 3 seats

```
 seats   decks   cards
  2-3      1      52 + 2 jokers  = 54
  4-6      2     104 + 2 jokers  = 106
  7-9      3     156 + 2 jokers  = 158
```

- **Decision:** `decks = ceil(seats / 3)` and the jokers are always added as a separate pair of 2.
- **Why:** this is the rule you gave: remove all jokers when there are several decks, then add back only 2. Building the jokers separately means that rule is one line instead of a special case.

## D6. A game has 2 to 12 seats

- **Decision:** the engine refuses fewer than 2 seats or more than 12.
- **Why:** your 1-player game is you against the computer, and the computer takes a seat, so the engine always sees at least 2. The upper limit of 12 is a sanity limit, not one of your rules. It is one constant (`MAX_PLAYERS`) if you want it different.
- **Note:** this treats the computer as a seat when counting decks.
