"""What one player is allowed to see.

`Game` holds the whole truth: every hand, the order of the draw pile, all of
it. A browser must never be sent that. These functions turn a `Game` into the
part of the truth that belongs to one seat:

* your own hand, card by card
* the table, in full, because the table is face up for everybody
* everyone else's hand as a *number*, never as cards
* the piles as sizes, plus the top discard, which is face up

Nothing here changes a game. These are read-only descriptions, built to be
turned straight into JSON.
"""

from __future__ import annotations

from typing import Any

from .cards import Card
from .game import Game
from .melds import Meld, Slot, meld_value


def card_view(card: Card) -> dict[str, Any]:
    """One card, as the screen needs it."""
    return {
        "id": card.id,
        "rank": card.rank,
        "suit": card.suit,
        "label": str(card),
        "is_joker": card.is_joker,
    }


def slot_view(slot: Slot) -> dict[str, Any]:
    """One position in a meld on the table, and what it counts as."""
    return {
        "card_id": slot.card.id,
        "rank": slot.rank,
        "suit": slot.suit,
        "label": str(slot.card),
        "counts_as": f"{slot.rank}{slot.suit}",
        "is_joker": slot.card.is_joker,
    }


def meld_view(meld: Meld) -> dict[str, Any]:
    return {
        "kind": meld.kind,
        "value": meld_value(meld),
        "slots": [slot_view(slot) for slot in meld.slots],
    }


def game_view(game: Game, seat: int) -> dict[str, Any]:
    """The whole game as seat `seat` is allowed to see it."""
    if not 0 <= seat < len(game.players):
        raise IndexError(f"there is no seat {seat} in a {len(game.players)}-player game")
    me = game.players[seat]
    return {
        "seat": seat,
        "phase": game.phase.value,
        "current": game.current,
        "is_over": game.is_over,
        "winner": game.winner,
        "winner_name": game.players[game.winner].name if game.winner is not None else None,
        "your_turn": game.current == seat and not game.is_over,
        "draw_pile_size": len(game.draw_pile),
        "discard_pile_size": len(game.discard_pile),
        "discard_top": card_view(game.discard_pile[-1]) if game.discard_pile else None,
        "you": {
            "name": me.name,
            "is_down": me.is_down,
            "hand": [card_view(card) for card in me.hand],
        },
        "players": [
            {
                "seat": other,
                "name": player.name,
                "cards": len(player.hand),
                "is_down": player.is_down,
                "is_you": other == seat,
            }
            for other, player in enumerate(game.players)
        ],
        "table": [
            {"index": index, "owner": placed.owner, "owner_name": game.players[placed.owner].name, **meld_view(placed.meld)}
            for index, placed in enumerate(game.table)
        ],
    }
