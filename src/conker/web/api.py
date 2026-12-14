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
from ..game import Game, IllegalMove, Phase
from ..melds import InvalidMeld, Slot
from ..simulate import DEFAULT_NAMES, NarratedGame
from ..view import game_view

HUMAN_SEAT = 0
MAX_LOG_LINES = 200
STATIC = Path(__file__).parent / "static"


@dataclass
class Session:
    """One game in progress, plus the running commentary."""

    game: Game
    rng: random.Random
    log: list[str] = field(default_factory=list)

    @property
    def narrated(self) -> NarratedGame:
        return NarratedGame(self.game, self.log)

    def let_the_computers_play(self) -> None:
        """Play every computer turn until it is the human's turn again."""
        for _ in range(500):
            if self.game.is_over or self.game.current == HUMAN_SEAT:
                return
            if not play_turn(self.narrated, self.rng):
                self.log.append(
                    f"{self.game.players[self.game.current].name} holds only jokers and cannot discard, "
                    "so the game is stuck"
                )
                return

    def reply(self) -> dict:
        return {"view": game_view(self.game, HUMAN_SEAT), "log": self.log[-MAX_LOG_LINES:]}


games: dict[str, Session] = {}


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


def _card_in_hand(session: Session, card_id: int) -> Card:
    for card in session.game.players[HUMAN_SEAT].hand:
        if card.id == card_id:
            return card
    raise HTTPException(400, "you are not holding that card")


def _slot(session: Session, spec: SlotSpec) -> Slot:
    card = _card_in_hand(session, spec.card_id)
    if not card.is_joker:
        return Slot.natural(card)
    if not spec.rank or not spec.suit:
        raise HTTPException(400, "a joker must say which card it stands for")
    try:
        return Slot.joker(card, spec.rank, spec.suit)
    except InvalidMeld as problem:
        raise HTTPException(400, str(problem)) from problem


def _slots(session: Session, specs: list[SlotSpec]) -> list[Slot]:
    return [_slot(session, spec) for spec in specs]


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
    session.log.append(f"A new game for {request.players}. You are {names[0]}.")
    session.log.append(f"{game.players[game.current].name} starts with 14 cards and may only discard.")
    session.let_the_computers_play()
    game_id = uuid.uuid4().hex
    games[game_id] = session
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
            game.take_discard(HUMAN_SEAT, [_slots(session, spec) for spec in move.melds])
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
    session.let_the_computers_play()
    return session.reply()


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
