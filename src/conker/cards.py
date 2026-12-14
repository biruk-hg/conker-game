"""Cards and decks.

This file is plain data. It knows what a card is and how many decks a game
needs, but nothing about the rules of Conker.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Sequence

SUITS = ("S", "H", "D", "C")  # spades, hearts, diamonds, clubs
RANKS = ("A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K")
JOKER = "JOKER"

PLAYERS_PER_DECK = 3
MIN_PLAYERS = 2
MAX_PLAYERS = 12
JOKERS_IN_GAME = 2


@dataclass(frozen=True)
class Card:
    """One physical card.

    `id` tells apart two identical cards that come from different decks
    (the two 7 of hearts in a two-deck game, for example).
    """

    id: int
    rank: str
    suit: str | None

    def __post_init__(self) -> None:
        if self.rank == JOKER:
            if self.suit is not None:
                raise ValueError("a joker has no suit")
        elif self.rank not in RANKS or self.suit not in SUITS:
            raise ValueError(f"not a real card: rank={self.rank!r} suit={self.suit!r}")

    @property
    def is_joker(self) -> bool:
        return self.rank == JOKER

    def __str__(self) -> str:
        return "JK" if self.is_joker else f"{self.rank}{self.suit}"


def decks_needed(num_players: int) -> int:
    """One deck for every 3 seats, rounded up."""
    _check_player_count(num_players)
    return math.ceil(num_players / PLAYERS_PER_DECK)


def build_deck(num_players: int) -> list[Card]:
    """All the cards for a game: the needed decks plus exactly two jokers."""
    cards: list[Card] = []
    next_id = 0
    for _ in range(decks_needed(num_players)):
        for suit in SUITS:
            for rank in RANKS:
                cards.append(Card(next_id, rank, suit))
                next_id += 1
    for _ in range(JOKERS_IN_GAME):
        cards.append(Card(next_id, JOKER, None))
        next_id += 1
    return cards


def shuffled(cards: Sequence[Card], rng: random.Random) -> list[Card]:
    """A shuffled copy. The original list is left alone."""
    copy = list(cards)
    rng.shuffle(copy)
    return copy


def _check_player_count(num_players: int) -> None:
    if not MIN_PLAYERS <= num_players <= MAX_PLAYERS:
        raise ValueError(f"a game needs {MIN_PLAYERS} to {MAX_PLAYERS} seats, not {num_players}")
