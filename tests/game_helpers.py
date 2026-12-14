"""Helpers for building games in a known state, so each test sets up only what it needs."""

from helpers import cards, slots

from conker.game import Game, PlacedMeld, Phase, Player
from conker.melds import make_meld


def empty_game(num_players=3, current=0, phase=Phase.DRAW) -> Game:
    """A game with empty hands and piles. Tests then give players the cards they need."""
    players = [Player(f"P{i}") for i in range(num_players)]
    return Game(players, draw_pile=[], current=current, phase=phase)


def give(game: Game, player: int, text: str):
    """Add cards (written as text) to a player's hand and return them."""
    new_cards = cards(text)
    game.players[player].hand.extend(new_cards)
    return new_cards


def put_on_table(game: Game, owner: int, text: str) -> None:
    """Lay a meld (written as text) on the table as if `owner` had played it."""
    game.table.append(PlacedMeld(owner, make_meld(slots(text))))


def snapshot(game: Game):
    """Everything that can change in a game, so a test can prove a refused move changed nothing."""
    return (
        tuple(tuple(card.id for card in player.hand) for player in game.players),
        tuple(card.id for card in game.draw_pile),
        tuple(card.id for card in game.discard_pile),
        tuple((placed.owner, str(placed.meld)) for placed in game.table),
        game.current,
        game.phase,
        game.winner,
        tuple(player.is_down for player in game.players),
    )
