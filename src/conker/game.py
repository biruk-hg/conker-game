"""The rules of Conker, one move at a time.

A `Game` holds everything that is true about a game in progress: who holds
which cards, what is in the piles, what is on the table and whose turn it is.
Every move is a method (`draw_from_deck`, `discard`, ...). A method either
carries out the move completely or raises `IllegalMove` and changes nothing.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum

from .cards import Card, build_deck, shuffled
from .melds import Meld

HAND_SIZE = 13


class IllegalMove(Exception):
    """The move breaks a rule of the game. The game is left exactly as it was."""


class Phase(Enum):
    """Which step of a turn the current player is on."""

    DISCARD_ONLY = "discard_only"  # the starter's first turn: they only discard
    DRAW = "draw"  # at the start of every other turn
    ACTION = "action"  # after drawing: play melds, then discard
    OVER = "over"


@dataclass
class Player:
    name: str
    hand: list[Card] = field(default_factory=list)
    is_down: bool = False


@dataclass(frozen=True)
class PlacedMeld:
    """A meld on the table and the seat that laid it."""

    owner: int
    meld: Meld


@dataclass
class Game:
    players: list[Player]
    draw_pile: list[Card]  # the top of the pile is the last card in the list
    discard_pile: list[Card] = field(default_factory=list)  # so is the top discard
    table: list[PlacedMeld] = field(default_factory=list)
    current: int = 0
    phase: Phase = Phase.DRAW
    winner: int | None = None
    rng: random.Random = field(default_factory=random.Random, repr=False)

    @classmethod
    def new(
        cls,
        num_players: int,
        names: list[str] | None = None,
        rng: random.Random | None = None,
    ) -> Game:
        """Shuffle and deal a new game. Pass a seeded `rng` to get the same deal again."""
        rng = rng or random.Random()
        deck = shuffled(build_deck(num_players), rng)  # also checks the seat count
        names = list(names) if names else [f"Player {n + 1}" for n in range(num_players)]
        if len(names) != num_players:
            raise ValueError(f"expected {num_players} names, got {len(names)}")
        starter = rng.randrange(num_players)
        players = []
        position = 0
        for seat, name in enumerate(names):
            size = HAND_SIZE + 1 if seat == starter else HAND_SIZE
            players.append(Player(name, deck[position : position + size]))
            position += size
        return cls(
            players,
            draw_pile=deck[position:],
            current=starter,
            phase=Phase.DISCARD_ONLY,
            rng=rng,
        )

    @property
    def is_over(self) -> bool:
        return self.phase is Phase.OVER

    def all_cards(self) -> list[Card]:
        """Every card in the game, wherever it is. Handy for checking none go missing."""
        found = [card for player in self.players for card in player.hand]
        found += self.draw_pile + self.discard_pile
        found += [card for placed in self.table for card in placed.meld.cards]
        return found

    # ----- moves ---------------------------------------------------------

    def draw_from_deck(self, player: int) -> Card | None:
        """Take the top card of the draw pile. Always allowed at the start of your turn."""
        self._check_turn(player, Phase.DRAW)
        if not self.draw_pile:
            self._reshuffle_discards()
        if not self.draw_pile:
            self.phase = Phase.OVER  # nothing left to draw, so nobody wins
            return None
        card = self.draw_pile.pop()
        self.players[player].hand.append(card)
        self.phase = Phase.ACTION
        return card

    def discard(self, player: int, card: Card) -> None:
        """End your turn by discarding one card. Discarding your last card wins."""
        self._check_turn(player, Phase.ACTION, Phase.DISCARD_ONLY)
        hand = self.players[player].hand
        if card not in hand:
            raise IllegalMove(f"you do not hold {card}")
        if card.is_joker:
            raise IllegalMove("a joker can never be discarded")
        hand.remove(card)
        self.discard_pile.append(card)
        if not hand:
            self.winner = player
            self.phase = Phase.OVER
        else:
            self.current = (self.current + 1) % len(self.players)
            self.phase = Phase.DRAW

    # ----- helpers -------------------------------------------------------

    def _check_turn(self, player: int, *allowed: Phase) -> None:
        """Refuse the move unless it is this player's turn and this step allows it."""
        if self.phase is Phase.OVER:
            raise IllegalMove("the game is over")
        if player != self.current:
            raise IllegalMove("it is not your turn")
        if self.phase not in allowed:
            raise IllegalMove(f"you cannot do that now (it is the {self.phase.value} step)")

    def _reshuffle_discards(self) -> None:
        """Turn the discards into a new draw pile, keeping the top discard where it is."""
        if len(self.discard_pile) < 2:
            return
        top = self.discard_pile.pop()
        self.draw_pile = shuffled(self.discard_pile, self.rng)
        self.discard_pile = [top]
