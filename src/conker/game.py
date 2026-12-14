"""The rules of Conker, one move at a time.

A `Game` holds everything that is true about a game in progress: who holds
which cards, what is in the piles, what is on the table and whose turn it is.
Every move is a method (`draw_from_deck`, `discard`, ...). A method either
carries out the move completely or raises `IllegalMove` and changes nothing.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Sequence

from . import melds
from .cards import Card, build_deck, shuffled
from .melds import InvalidMeld, Meld, Slot, make_meld, meld_value

HAND_SIZE = 13
DOWN_VALUE = 41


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

    def take_discard(self, player: int, going_down: Sequence[Sequence[Slot]] = ()) -> Card:
        """Take the top discard instead of drawing.

        A player who is not down yet may only do this by going down at the same
        time: `going_down` is the melds they show, worth 41 or more points.
        The taken card joins their hand first, so it may be part of those melds.
        """
        self._check_turn(player, Phase.DRAW)
        me = self.players[player]
        if not self.discard_pile:
            raise IllegalMove("the discard pile is empty")
        top = self.discard_pile[-1]
        pool = me.hand + [top]
        laid = _build_melds(pool, going_down)
        if not me.is_down:
            if not laid:
                raise IllegalMove(
                    f"you can only take the discard by going down (melds worth {DOWN_VALUE} points or more); "
                    "draw from the deck instead"
                )
            _require_value(laid)
        # Every check has passed. From here on we change the game.
        self.discard_pile.pop()
        me.hand.append(top)
        self._place(player, laid)
        self.phase = Phase.ACTION
        return top

    def lay_melds(self, player: int, melds_to_lay: Sequence[Sequence[Slot]]) -> None:
        """Put melds from your hand on the table.

        The first time (going down) they must be worth 41 or more points together.
        After that, any legal meld is fine.
        """
        self._check_turn(player, Phase.ACTION)
        me = self.players[player]
        if not melds_to_lay:
            raise IllegalMove("no melds given")
        laid = _build_melds(me.hand, melds_to_lay)
        if not me.is_down:
            _require_value(laid)
        self._place(player, laid)

    def extend_meld(self, player: int, meld_index: int, additions: Sequence[Slot]) -> None:
        """Add cards to a run on the table, at either end. Only players who are down may."""
        self._check_turn(player, Phase.ACTION)
        me = self.players[player]
        _require_down(me, "add cards to the table")
        placed = self._placed(meld_index)
        added = [slot.card for slot in additions]
        _require_held(me.hand, added)
        try:
            bigger = melds.extend_meld(placed.meld, additions)
        except InvalidMeld as error:
            raise IllegalMove(str(error)) from error
        _require_discardable(me.hand, added)
        for card in added:
            me.hand.remove(card)
        self.table[meld_index] = replace(placed, meld=bigger)

    def swap_joker(self, player: int, meld_index: int, slot_index: int, card: Card) -> Card:
        """Put the real card where a joker stands on the table and take the joker.

        Only players who are down may. Returns the joker, which is now in your hand.
        """
        self._check_turn(player, Phase.ACTION)
        me = self.players[player]
        _require_down(me, "swap a joker")
        placed = self._placed(meld_index)
        _require_held(me.hand, [card])
        try:
            changed, joker = melds.swap_joker(placed.meld, slot_index, card)
        except InvalidMeld as error:
            raise IllegalMove(str(error)) from error
        _require_discardable(me.hand, [card])
        me.hand.remove(card)
        me.hand.append(joker)
        self.table[meld_index] = replace(placed, meld=changed)
        return joker

    def discard(self, player: int, card: Card) -> None:
        """End your turn by discarding one card. Discarding your last card wins."""
        self._check_turn(player, Phase.ACTION, Phase.DISCARD_ONLY)
        hand = self.players[player].hand
        if card not in hand:
            raise IllegalMove(f"you do not hold {card}")
        if card.is_joker and len(hand) > 1:
            raise IllegalMove(
                "a joker can only be discarded as your last card, to win the game"
            )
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

    def _placed(self, meld_index: int) -> PlacedMeld:
        if not 0 <= meld_index < len(self.table):
            raise IllegalMove("there is no such meld on the table")
        return self.table[meld_index]

    def _place(self, player: int, laid: list[Meld]) -> None:
        """Move already-checked melds from a hand onto the table."""
        me = self.players[player]
        for meld in laid:
            for card in meld.cards:
                me.hand.remove(card)
            self.table.append(PlacedMeld(player, meld))
        if laid:
            me.is_down = True

    def _reshuffle_discards(self) -> None:
        """Turn the discards into a new draw pile, keeping the top discard where it is."""
        if len(self.discard_pile) < 2:
            return
        top = self.discard_pile.pop()
        self.draw_pile = shuffled(self.discard_pile, self.rng)
        self.discard_pile = [top]


def _build_melds(pool: list[Card], specs: Sequence[Sequence[Slot]]) -> list[Meld]:
    """Check every meld is legal and uses only cards from `pool`. Changes nothing."""
    built = []
    for spec in specs:
        try:
            built.append(make_meld(spec))
        except InvalidMeld as error:
            raise IllegalMove(str(error)) from error
    used = [card for meld in built for card in meld.cards]
    _require_held(pool, used)
    _require_discardable(pool, used)
    return built


def _require_down(player: Player, action: str) -> None:
    if not player.is_down:
        raise IllegalMove(f"you must go down before you can {action}")


def _require_held(pool: list[Card], cards: list[Card]) -> None:
    """Every card must be in `pool`, and none may appear twice."""
    if len(set(cards)) != len(cards):
        raise IllegalMove("the same card cannot be used twice")
    missing = [card for card in cards if card not in pool]
    if missing:
        raise IllegalMove("you do not hold " + ", ".join(str(card) for card in missing))


def _require_value(laid: list[Meld]) -> None:
    total = sum(meld_value(meld) for meld in laid)
    if total < DOWN_VALUE:
        raise IllegalMove(f"going down needs at least {DOWN_VALUE} points; those melds are worth {total}")


def _require_discardable(pool: list[Card], used: list[Card]) -> None:
    """After playing `used`, the hand must still hold something it can discard.

    Normally that means a card that is not a joker. The exception is a hand
    left holding exactly one joker: that joker may be discarded, because doing
    so empties the hand and wins the game.
    """
    left = [card for card in pool if card not in used]
    if any(not card.is_joker for card in left):
        return
    if len(left) == 1:
        return
    raise IllegalMove("you must keep a card that is not a joker, to discard at the end of your turn")
