"""Reading cards from short text such as "10H", "AS" or "JK".

Handy in tests and for debugging. The engine itself never needs it.
"""

from __future__ import annotations

from .cards import JOKER, RANKS, SUITS, Card


def parse_card(text: str, card_id: int) -> Card:
    """Turn text like "10H" into a Card with the given id."""
    cleaned = text.strip().upper()
    if cleaned in ("JK", "JOKER"):
        return Card(card_id, JOKER, None)
    rank, suit = cleaned[:-1], cleaned[-1:]
    if rank not in RANKS or suit not in SUITS:
        raise ValueError(f"cannot read {text!r} as a card (try '10H', 'AS' or 'JK')")
    return Card(card_id, rank, suit)
