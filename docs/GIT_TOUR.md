# A tour of this repository's git history

The history is written to be read. Each step of the work is its own commit, and the commit messages explain why, not only what.

## Commit prefixes

| Prefix | Meaning |
| --- | --- |
| `feat:` | New behaviour in the game |
| `test:` | Tests (usually added before the code that satisfies them) |
| `docs:` | Documentation only |
| `build:` / `chore:` | Setup and housekeeping |
| `Merge ...` | A finished branch joining `main` |

## The shape of the history

```
 main ----o----o----o---------M-----------M------------M----------M
                              |           |            |          |
 feat/cards   test -> feat -> docs ------>|            |          |
 feat/melds           test -> feat -> test -> feat -> docs -------->|
 feat/game                      test -> feat (x3 rounds)  -> docs ->|
```

Each feature lives on its own branch. It is merged into `main` with a merge commit only when its tests pass.

## Commands to try

```bash
git log --oneline --graph            # the whole story, with branches
git log --reverse --oneline          # oldest first, in the order the work happened
git show <hash>                      # one commit: its message and exactly what changed
git log --stat                       # which files each commit touched
git log -p -- src/conker/melds.py    # the full life story of one file
git log --grep "^test:" --oneline    # only the test commits
```

## Watch a test fail, then pass

This is the test-first habit made visible. Pick any feature, for example cards:

```bash
git log --oneline --grep "failing tests for cards"   # copy the hash it prints
git switch --detach <hash>                           # go back to that moment
python3 -m pytest -q                                 # red: the code does not exist yet
git switch main                                      # come back to the present
python3 -m pytest -q                                 # green
```

`git switch --detach` lets you look around in the past without changing anything. `git switch main` always brings you back.

## A reading order that builds understanding

1. `docs/RULES.md`: what the game is.
2. `docs/DECISIONS.md`: why each choice was made (D1 to D26).
3. `git log --reverse --oneline`: how the work unfolded.
4. For each feature, `git show` the `test:` commit first, then the `feat:` commit after it. The tests say what should happen. The code says how.

## Phase 2: the web app

The same rhythm as Phase 1 — a `test:` commit that fails, then a `feat:` commit that makes it
pass — now applied to the server and the browser. Four pairs are worth reading in order:

```bash
git log --oneline --reverse main
```

1. **The view.** `test: describe the per-player view...` then `feat: add the per-player view...`.
   Check out the test commit and run `python -m pytest tests/test_view.py` to watch it fail, then
   move forward one commit and watch it pass.
2. **The API.** The test commit lays down the rules of the HTTP layer before any of it exists.
3. **The check endpoint.** The test says the browser must be able to score melds without playing
   them. Read the commit message for why that endpoint exists at all.
4. **The hardening.** `test: a public server needs a health check, headers and a memory limit`.

One commit is not a pair: `fix: a hidden section was still being shown`. That is what a bug fix
looks like in this repository — the message says what was wrong, why the CSS behaved that way,
and how it was found (a screenshot at 390px, not reasoning).

To see a single file's whole story:

```bash
git log --oneline --follow -- src/conker/web/api.py
```
