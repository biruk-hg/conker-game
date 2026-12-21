"""Melds: the groups of cards that go face-up on the table.

There are two kinds:
  run  - 3 or more cards of one suit in a row (8H 7H 6H 5H 4H)
  set  - a four of a kind: 4 cards of the same rank in 4 different suits

This file only answers "is this group of cards a legal meld?". It knows
nothing about turns, hands or who is allowed to play.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .cards import RANKS, SUITS, Card

RUN = "run"
SET = "set"

MIN_RUN_LENGTH = 3
MIN_SET_SIZE = 3
MAX_SET_SIZE = 4

ACE_LOW = 1
ACE_HIGH = 14

_RANK_NUMBER = {
    "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7,
    "8": 8, "9": 9, "10": 10, "J": 11, "Q": 12, "K": 13,
}  # fmt: skip


class InvalidMeld(ValueError):
    """The cards given do not form a legal meld."""


@dataclass(frozen=True)
class Slot:
    """One position in a meld: a physical card plus the card it counts as.

    For a normal card the two are the same. A joker says which card it stands for.
    """

    card: Card
    rank: str
    suit: str

    def __post_init__(self) -> None:
        if self.rank not in RANKS or self.suit not in SUITS:
            raise InvalidMeld(f"{self.rank}{self.suit} is not a real card")
        if not self.card.is_joker and (self.card.rank, self.card.suit) != (self.rank, self.suit):
            raise InvalidMeld(f"{self.card} cannot stand for {self.rank}{self.suit}; only a joker can")

    @classmethod
    def natural(cls, card: Card) -> Slot:
        """A normal card counting as itself."""
        if card.is_joker:
            raise InvalidMeld("a joker must say which card it stands for")
        return cls(card, card.rank, card.suit)

    @classmethod
    def joker(cls, card: Card, rank: str, suit: str) -> Slot:
        """A joker standing in for the given rank and suit."""
        if not card.is_joker:
            raise InvalidMeld(f"{card} is not a joker")
        return cls(card, rank, suit)

    def __str__(self) -> str:
        if self.card.is_joker:
            return f"JK={self.rank}{self.suit}"
        return str(self.card)


@dataclass(frozen=True)
class Meld:
    """A legal meld. Build one with `make_meld`, never by hand."""

    kind: str
    slots: tuple[Slot, ...]  # runs are stored low to high
    numbers: tuple[int, ...] = ()  # runs only: each slot's number (an ace is 1 or 14)

    @property
    def cards(self) -> tuple[Card, ...]:
        return tuple(slot.card for slot in self.slots)

    def __str__(self) -> str:
        return " ".join(str(slot) for slot in self.slots)


def make_meld(slots: Sequence[Slot]) -> Meld:
    """Check the slots form a legal meld and return it, or raise InvalidMeld.

    This is the one place that decides what a legal meld is.
    """
    slots = tuple(slots)
    if len(slots) < MIN_RUN_LENGTH:
        raise InvalidMeld(f"a meld needs at least {MIN_RUN_LENGTH} cards")
    if len({slot.card for slot in slots}) != len(slots):
        raise InvalidMeld("the same card is used twice")
    if len({slot.rank for slot in slots}) == 1:
        return _make_set(slots)
    return _make_run(slots)


def meld_value(meld: Meld) -> int:
    """How many points a meld is worth toward going down.

    Jokers are worth 0. An ace is worth 11 in a four of a kind and at the high
    end of a run (next to a king), and 1 at the low end of a run (next to a two).
    """
    total = 0
    for position, slot in enumerate(meld.slots):
        if slot.card.is_joker:
            continue
        ace_is_high = meld.kind == SET or meld.numbers[position] == ACE_HIGH
        total += _points(slot.rank, ace_is_high)
    return total


def extend_meld(meld: Meld, additions: Sequence[Slot]) -> Meld:
    """A bigger meld made by adding cards. The old meld is untouched.

    A run grows at either end. A three of a kind grows to four by adding the
    one suit it is missing. A four of a kind has nowhere left to go.
    """
    if meld.kind == SET and len(meld.slots) >= MAX_SET_SIZE:
        raise InvalidMeld("a four of a kind is already full")
    if not additions:
        raise InvalidMeld("there is nothing to add")
    try:
        return make_meld(meld.slots + tuple(additions))
    except InvalidMeld as error:
        raise InvalidMeld(f"those cards do not extend {meld}: {error}") from error


def swap_joker(meld: Meld, position: int, real_card: Card) -> tuple[Meld, Card]:
    """Put the real card where a joker stands. Returns the new meld and the freed joker."""
    if not 0 <= position < len(meld.slots):
        raise InvalidMeld("there is no such position in that meld")
    slot = meld.slots[position]
    if not slot.card.is_joker:
        raise InvalidMeld(f"{slot.card} is not a joker")
    if real_card.is_joker:
        raise InvalidMeld("a joker can only be replaced by a real card")
    if (real_card.rank, real_card.suit) != (slot.rank, slot.suit):
        raise InvalidMeld(f"that joker stands for {slot.rank}{slot.suit}, not {real_card}")
    replaced = meld.slots[:position] + (Slot.natural(real_card),) + meld.slots[position + 1 :]
    return make_meld(replaced), slot.card


def _points(rank: str, ace_is_high: bool) -> int:
    if rank == "A":
        return 11 if ace_is_high else 1
    if rank in ("J", "Q", "K"):
        return 10
    return int(rank)


def _make_set(slots: tuple[Slot, ...]) -> Meld:
    """Three or four cards of one rank, each in a different suit.

    Several decks are in play at most table sizes, so a hand can hold the same
    card twice. Two nines of spades are still two nines of spades: a set is
    counted by suit, not by card.
    """
    if not MIN_SET_SIZE <= len(slots) <= MAX_SET_SIZE:
        raise InvalidMeld(
            f"a set is {MIN_SET_SIZE} or {MAX_SET_SIZE} cards of one rank, not {len(slots)}"
        )
    if len({slot.suit for slot in slots}) != len(slots):
        raise InvalidMeld("a set needs its cards in different suits")
    return Meld(SET, tuple(sorted(slots, key=lambda slot: SUITS.index(slot.suit))))


def _make_run(slots: tuple[Slot, ...]) -> Meld:
    if len({slot.suit for slot in slots}) != 1:
        raise InvalidMeld("all the cards in a run must be the same suit")
    ordered = _order_run(slots)
    if ordered is None:
        raise InvalidMeld("a run needs consecutive ranks (an ace can be low or high, but it cannot wrap around)")
    ordered_slots, numbers = ordered
    return Meld(RUN, tuple(ordered_slots), tuple(numbers))


def _order_run(slots: Sequence[Slot]) -> tuple[list[Slot], list[int]] | None:
    """Sort a run low to high, trying the ace as low (1) and then as high (14).

    Returns the sorted slots and their numbers, or None if they are not consecutive.
    """
    for ace in (ACE_LOW, ACE_HIGH):
        keyed = sorted(
            (ace if slot.rank == "A" else _RANK_NUMBER[slot.rank], position)
            for position, slot in enumerate(slots)
        )
        numbers = [number for number, _ in keyed]
        if all(after == before + 1 for before, after in zip(numbers, numbers[1:])):
            return [slots[position] for _, position in keyed], numbers
    return None
