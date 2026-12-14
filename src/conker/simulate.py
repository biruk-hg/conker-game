"""Watch the computer play a whole game and read what happened.

    python -m conker.simulate --players 3 --seed 7

The rules live in `Game`; the players are `conker.bots`. This module only
*describes*: it wraps a game so every successful move also writes a sentence.
A refused move writes nothing, because it did not happen.
"""

from __future__ import annotations

import argparse
import random
from dataclasses import dataclass

from .bots import play_turn
from .cards import RANKS, SUITS, decks_needed
from .game import Game, Phase
from .melds import Meld, Slot, meld_value

MAX_TURNS = 400
DEFAULT_NAMES = ["Abe", "Bea", "Cy", "Dee", "Eli", "Fay", "Gus", "Hal", "Ivy", "Jo", "Kai", "Lu"]


def show_slot(slot: Slot) -> str:
    return f"JK(as {slot.rank}{slot.suit})" if slot.card.is_joker else str(slot.card)


def show_meld(meld: Meld) -> str:
    cards = " ".join(show_slot(slot) for slot in meld.slots)
    return f"{meld.kind} [{cards}] worth {meld_value(meld)}"


def show_hand(cards) -> str:
    def order(card):
        if card.is_joker:
            return (9, 0)
        return (SUITS.index(card.suit), RANKS.index(card.rank))

    return " ".join(str(card) for card in sorted(cards, key=order))


class NarratedGame:
    """Looks like a `Game` to the bot, but writes a line for each move that works."""

    def __init__(self, game: Game, log: list[str]):
        self._game = game
        self._log = log

    def __getattr__(self, name):  # everything that is not a move: just ask the real game
        return getattr(self._game, name)

    def _name(self, seat: int) -> str:
        return self._game.players[seat].name

    def draw_from_deck(self, seat):
        before = list(self._game.players[seat].hand)
        self._game.draw_from_deck(seat)
        card = next(c for c in self._game.players[seat].hand if c not in before)
        self._log.append(f"{self._name(seat)} draws {card} from the deck")

    def take_discard(self, seat, going_down=()):
        game = self._game
        card, table_before = game.discard_pile[-1], len(game.table)
        game.take_discard(seat, going_down)
        line = f"{self._name(seat)} takes {card} from the discard pile"
        if going_down:
            line += " and goes down: " + "; ".join(show_meld(p.meld) for p in game.table[table_before:])
        self._log.append(line)

    def lay_melds(self, seat, specs):
        game = self._game
        was_down, table_before = game.players[seat].is_down, len(game.table)
        game.lay_melds(seat, specs)
        verb = "lays down" if was_down else "goes down"
        melds = "; ".join(show_meld(p.meld) for p in game.table[table_before:])
        self._log.append(f"{self._name(seat)} {verb}: {melds}")

    def extend_meld(self, seat, meld_index, additions):
        game = self._game
        game.extend_meld(seat, meld_index, additions)
        added = " ".join(show_slot(s) for s in additions)
        self._log.append(
            f"{self._name(seat)} adds {added} to a meld on the table, now {show_meld(game.table[meld_index].meld)}"
        )

    def swap_joker(self, seat, meld_index, slot_index, card):
        game = self._game
        game.swap_joker(seat, meld_index, slot_index, card)
        self._log.append(
            f"{self._name(seat)} swaps {card} for a joker and keeps the joker; "
            f"the meld is now {show_meld(game.table[meld_index].meld)}"
        )

    def discard(self, seat, card):
        self._game.discard(seat, card)
        self._log.append(f"{self._name(seat)} discards {card}")


@dataclass
class Result:
    game: Game
    lines: list[str]
    seed: int


def simulate(num_players: int, seed: int | None = None, names: list[str] | None = None) -> Result:
    """Play one complete game with computer players and return the transcript."""
    seed = random.randrange(10**6) if seed is None else seed
    rng = random.Random(seed)
    names = names or DEFAULT_NAMES[:num_players]
    game = Game.new(num_players, names=names, rng=rng)
    lines: list[str] = []
    narrated = NarratedGame(game, lines)

    decks = decks_needed(num_players)
    lines.append(f"Game of {num_players} players (seed {seed}): {decks} deck{'s' if decks > 1 else ''} + 2 jokers")
    starter = game.current
    for seat, player in enumerate(game.players):
        lines.append(f"{player.name} is dealt {len(player.hand)} cards: {show_hand(player.hand)}")
    lines.append(f"{names[starter]} starts (14 cards) and may only discard on the first turn")

    for turn in range(1, MAX_TURNS + 1):
        if game.is_over:
            break
        me = game.current
        player = game.players[me]
        lines.append(f"--- Turn {turn}: {player.name} ({len(player.hand)} cards, {'down' if player.is_down else 'not down'}) ---")
        if not play_turn(narrated, rng):
            lines.append(f"{player.name} holds only jokers and cannot discard, so the game stops here")
            break
    if game.is_over:
        winner = game.players[game.winner]
        lines.append(f"{winner.name} wins with no cards left, after {turn} turns")
    elif not lines[-1].endswith("stops here"):
        lines.append(f"Nobody has won after {MAX_TURNS} turns")
    return Result(game, lines, seed)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Watch the computer play a game of Conker.")
    parser.add_argument("--players", type=int, default=3, help="seats at the table (2 to 12)")
    parser.add_argument("--seed", type=int, default=None, help="reuse a number to replay the same game")
    args = parser.parse_args(argv)
    print("\n".join(simulate(args.players, args.seed).lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
