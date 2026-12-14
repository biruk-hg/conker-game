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
