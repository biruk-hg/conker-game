# ኮንከር (Conker)

A family card game, rebuilt as a multiplayer web app. The game engine (the rules, in pure Python) comes first. A web backend, a database and a browser front end come after it.

## Status

Phase 1: the rules engine is being built and tested. There is no web interface yet.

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

## Project layout

| Path | What lives there |
| --- | --- |
| `src/conker/` | The game engine |
| `tests/` | Automated tests, one file per topic |
| `docs/RULES.md` | The rules of the game, written down precisely |
| `docs/DECISIONS.md` | Why the code looks the way it does |

## Roadmap

1. Phase 0: repository, tooling, rules spec
2. Phase 1: rules engine with tests (in progress)
3. Phase 2: web backend, live multiplayer, database
4. Phase 3: browser front end
5. Phase 4: security hardening, computer opponent
6. Phase 5: free hosting, automated checks, demo

## License

MIT
