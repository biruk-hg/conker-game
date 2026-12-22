"""The web server: one human against computer players.

The browser never holds the game. It asks the server to do things and is told
what it is allowed to see (`conker.view`). Every rule is checked here, on the
server, by the same engine the tests use. A browser that sends a move it is not
allowed to make gets a 400 and the game does not budge.

Run it:

    uvicorn conker.web.api:app --reload
"""

from __future__ import annotations

import random
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..bots import play_turn
from ..cards import Card
from ..game import DOWN_VALUE, Game, IllegalMove, Phase
from ..melds import InvalidMeld, Slot, make_meld, meld_value
from ..simulate import DEFAULT_NAMES, NarratedGame
from ..view import game_view

HUMAN_SEAT = 0
MAX_LOG_LINES = 200
# Games live in memory. Without a ceiling, anyone could press Deal in a loop
# until the machine ran out of memory, so the oldest game is dropped when a new
# one would take us over. Phase 2 moves them into a database.
MAX_GAMES = 500

# Told to the browser on every response. The page loads nothing but its own
# files and the fonts, talks to nobody else, and may not be put in a frame on
# somebody else's site.
CONTENT_SECURITY_POLICY = "; ".join([
    "default-src 'self'",
    "style-src 'self' https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com",
    "img-src 'self' data:",
    "script-src 'self'",
    "connect-src 'self'",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
])
SECURITY_HEADERS = {
    "Content-Security-Policy": CONTENT_SECURITY_POLICY,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=()",
}

# The narrator writes about everyone in the third person ("Abe draws 7H"). The
# human reads their own moves in the same log, where that comes out as "You
# draws 7H". These are the only verbs the narrator starts a sentence with.
SECOND_PERSON = {
    "draws": "draw",
    "takes": "take",
    "discards": "discard",
    "adds": "add",
    "swaps": "swap",
    "lays": "lay",
    "goes": "go",
    "wins": "win",
    "holds": "hold",
    "is": "are",
}
STATIC = Path(__file__).parent / "static"


def in_your_voice(line: str, name: str) -> str:
    """Rewrite the human's own moves from "You draws 7H" into "You draw 7H"."""
    if name != "You" or not line.startswith("You "):
        return line
    head, _, rest = line[4:].partition(" ")
    return f"You {SECOND_PERSON.get(head, head)} {rest}".rstrip()


@dataclass
class Session:
    """One game in progress, plus the running commentary."""

    game: Game
    rng: random.Random
    log: list[str] = field(default_factory=list)
    stuck: bool = False

    @property
    def narrated(self) -> NarratedGame:
        return NarratedGame(self.game, self.log)

    def play_one_computer_turn(self) -> bool:
        """Play a single computer turn. False if there was nothing to play.

        One turn, not all of them. The browser calls this once per computer,
        waiting in between, so their moves can be watched rather than arriving
        in a lump.
        """
        if self.stuck or self.game.is_over or self.game.current == HUMAN_SEAT:
            return False
        if not play_turn(self.narrated, self.rng):
            # Only jokers in hand and nothing to play them on. Nobody can move
            # again, so say so rather than leaving the turn with a player who
            # will never give it back.
            self.stuck = True
            self.log.append(
                f"{self.game.players[self.game.current].name} holds only jokers and cannot discard. "
                "Nobody can move, so the game ends with no winner."
            )
            return False
        return True

    def reply(self) -> dict:
        name = self.game.players[HUMAN_SEAT].name
        view = game_view(self.game, HUMAN_SEAT)
        view["stuck"] = self.stuck
        return {
            "view": view,
            "log": [in_your_voice(line, name) for line in self.log[-MAX_LOG_LINES:]],
        }


games: dict[str, Session] = {}


def remember(game_id: str, session: Session) -> None:
    """Keep a game, forgetting the oldest if we are already holding too many."""
    while len(games) >= MAX_GAMES:
        games.pop(next(iter(games)))
    games[game_id] = session


# ----- what the browser may send ------------------------------------------------


class NewGame(BaseModel):
    players: Annotated[int, Field(ge=2, le=12)] = 3
    name: str = "You"
    seed: int | None = None


class SlotSpec(BaseModel):
    """A card you are playing, and (for a joker) the card it stands for."""

    card_id: int
    rank: str | None = None
    suit: str | None = None


class Move(BaseModel):
    action: Literal["draw", "take_discard", "lay_melds", "extend", "swap_joker", "discard"]
    melds: list[list[SlotSpec]] = []
    cards: list[SlotSpec] = []
    meld_index: int | None = None
    slot_index: int | None = None
    card_id: int | None = None


# ----- turning what the browser sent into engine objects --------------------------


def _card_in_hand(session: Session, card_id: int, *, or_top_discard: bool = False) -> Card:
    """Find a card the player is allowed to play.

    Normally that means a card in their hand. While taking the discard it also
    means the card being taken: it is theirs the moment they take it, so the
    melds they go down with may use it.
    """
    for card in session.game.players[HUMAN_SEAT].hand:
        if card.id == card_id:
            return card
    if or_top_discard and session.game.discard_pile and session.game.discard_pile[-1].id == card_id:
        return session.game.discard_pile[-1]
    raise HTTPException(400, "you are not holding that card")


def _slot(session: Session, spec: SlotSpec, *, or_top_discard: bool = False) -> Slot:
    card = _card_in_hand(session, spec.card_id, or_top_discard=or_top_discard)
    if not card.is_joker:
        return Slot.natural(card)
    if not spec.rank or not spec.suit:
        raise HTTPException(400, "a joker must say which card it stands for")
    try:
        return Slot.joker(card, spec.rank, spec.suit)
    except InvalidMeld as problem:
        raise HTTPException(400, str(problem)) from problem


def _slots(session: Session, specs: list[SlotSpec], *, or_top_discard: bool = False) -> list[Slot]:
    return [_slot(session, spec, or_top_discard=or_top_discard) for spec in specs]


# ----- the app ------------------------------------------------------------------

app = FastAPI(title="ኮንከር (Conker)", description="A family card game, playable in a browser.")


def _session(game_id: str) -> Session:
    try:
        return games[game_id]
    except KeyError:
        raise HTTPException(404, "no game with that id; start a new one") from None


@app.post("/api/games")
def create_game(request: NewGame) -> dict:
    seed = random.randrange(10**9) if request.seed is None else request.seed
    rng = random.Random(seed)
    names = [request.name or "You"] + DEFAULT_NAMES[: request.players - 1]
    game = Game.new(request.players, names=names[: request.players], rng=rng)
    session = Session(game=game, rng=rng)
    session.log.append(f"A new game for {request.players}.")
    session.log.append(
        f"First turn goes to {game.players[game.current].name}, who holds 14 cards and may only discard."
    )
    game_id = uuid.uuid4().hex
    remember(game_id, session)
    return {"game_id": game_id, "seed": seed, **session.reply()}


@app.get("/api/games/{game_id}")
def read_game(game_id: str) -> dict:
    return _session(game_id).reply()


@app.post("/api/games/{game_id}/move")
def make_move(game_id: str, move: Move) -> dict:
    session = _session(game_id)
    game = session.narrated
    try:
        if move.action == "draw":
            game.draw_from_deck(HUMAN_SEAT)
        elif move.action == "take_discard":
            game.take_discard(
                HUMAN_SEAT, [_slots(session, spec, or_top_discard=True) for spec in move.melds]
            )
        elif move.action == "lay_melds":
            game.lay_melds(HUMAN_SEAT, [_slots(session, spec) for spec in move.melds])
        elif move.action == "extend":
            if move.meld_index is None:
                raise HTTPException(400, "say which meld on the table you are adding to")
            game.extend_meld(HUMAN_SEAT, move.meld_index, _slots(session, move.cards))
        elif move.action == "swap_joker":
            if move.meld_index is None or move.slot_index is None or move.card_id is None:
                raise HTTPException(400, "say which joker you are swapping and what for")
            game.swap_joker(HUMAN_SEAT, move.meld_index, move.slot_index, _card_in_hand(session, move.card_id))
        elif move.action == "discard":
            if move.card_id is None:
                raise HTTPException(400, "say which card you are discarding")
            game.discard(HUMAN_SEAT, _card_in_hand(session, move.card_id))
    except IllegalMove as problem:
        raise HTTPException(400, str(problem)) from problem
    except InvalidMeld as problem:
        raise HTTPException(400, str(problem)) from problem
    except IndexError:
        raise HTTPException(400, "there is no meld there") from None
    return session.reply()


@app.post("/api/games/{game_id}/advance")
def advance(game_id: str) -> dict:
    """Play one computer turn, if it is a computer's turn.

    The browser calls this on a timer so the other players appear to think.
    Nothing happens when the turn is yours, the game is over, or nobody can
    move; `advanced` says which it was.
    """
    session = _session(game_id)
    played = session.play_one_computer_turn()
    return {"advanced": played, **session.reply()}


class Proposal(BaseModel):
    melds: list[list[SlotSpec]] = []


@app.post("/api/games/{game_id}/check")
def check_melds(game_id: str, proposal: Proposal) -> dict:
    """Score a set of melds without playing them.

    The browser needs to show "28 of the 41 you need" while you are still
    choosing cards. It must not work that out for itself: the rules live in
    Python, so the browser asks. This changes nothing about the game.
    """
    session = _session(game_id)
    me = session.game.players[HUMAN_SEAT]
    answer: dict = {
        "ok": False,
        "melds": [],
        "total": 0,
        "already_down": me.is_down,
        "enough_to_go_down": False,
        "problem": None,
    }
    if not proposal.melds:
        answer["problem"] = "pick at least three cards"
        return answer
    try:
        built = [make_meld(_slots(session, spec, or_top_discard=True)) for spec in proposal.melds]
    except InvalidMeld as problem:
        answer["problem"] = str(problem)
        return answer
    except HTTPException as problem:
        answer["problem"] = problem.detail
        return answer
    answer["melds"] = [{"kind": meld.kind, "value": meld_value(meld)} for meld in built]
    answer["total"] = sum(entry["value"] for entry in answer["melds"])
    answer["ok"] = True
    answer["enough_to_go_down"] = answer["total"] >= DOWN_VALUE
    return answer


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    for header, value in SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    return response


@app.get("/healthz")
def health() -> dict:
    """The host asks this to find out whether the app is alive."""
    return {"ok": True, "games": len(games)}


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


class FreshStatic(StaticFiles):
    """Static files a browser must check with us before reusing.

    Without this the browser decides for itself how long it may keep a copy,
    and it can go on using an old stylesheet for hours. That is not a
    theoretical worry: a stale stylesheet here once left the page running new
    JavaScript against old CSS, and a card being dragged kept its place in the
    row while being drawn somewhere else entirely.

    `no-cache` does not mean "do not store". The browser still keeps the file
    and still asks us whether its copy is current; when it is, the answer is a
    304 with no body. The cost is one small request per file per load, which is
    nothing next to serving someone a page that is half an old version.
    """

    def is_not_modified(self, response_headers, request_headers) -> bool:
        return super().is_not_modified(response_headers, request_headers)

    async def get_response(self, path: str, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/static", FreshStatic(directory=STATIC), name="static")
