"""What one player is allowed to see.

The browser is given a *view* of the game, not the game. A view shows your own
hand, everything on the table, and only the size of everybody else's hand. If
other players' cards appeared here, anyone could read them out of the network
tab, and the game would be unplayable.
"""

import random

import pytest

from conker.game import Game
from conker.view import card_view, game_view


def three_player_game():
    return Game.new(3, names=["You", "Bea", "Cy"], rng=random.Random(7))


def test_card_view_has_what_a_screen_needs():
    game = three_player_game()
    card = game.players[0].hand[0]
    shown = card_view(card)
    assert shown["id"] == card.id
    assert shown["label"] == str(card)
    assert shown["is_joker"] is False


def test_you_see_your_own_hand():
    game = three_player_game()
    view = game_view(game, 0)
    assert len(view["you"]["hand"]) == len(game.players[0].hand)
    assert view["you"]["name"] == "You"


def ids_mentioned_anywhere(value):
    """Every card id reachable from a view, however deeply it is nested."""
    found = set()
    if isinstance(value, dict):
        if "id" in value and "label" in value:
            found.add(value["id"])
        for item in value.values():
            found |= ids_mentioned_anywhere(item)
        if "card_id" in value:
            found.add(value["card_id"])
    elif isinstance(value, (list, tuple)):
        for item in value:
            found |= ids_mentioned_anywhere(item)
    return found


def test_you_never_see_another_hand():
    game = three_player_game()
    view = game_view(game, 0)
    visible = ids_mentioned_anywhere(view)
    mine = {card.id for card in game.players[0].hand}
    for other in (1, 2):
        for card in game.players[other].hand:
            assert card.id not in visible, f"{card} is in another player's hand but shows in the view"
    assert mine <= visible, "your own hand should be in your view"
    for opponent in view_opponents(view):
        assert "hand" not in opponent
        assert isinstance(opponent["cards"], int)


def view_opponents(view):
    return [p for p in view["players"] if not p["is_you"]]


def test_opponent_card_counts_are_right():
    game = three_player_game()
    view = game_view(game, 0)
    for player in view["players"]:
        assert player["cards"] == len(game.players[player["seat"]].hand)


def test_the_table_is_public():
    game = three_player_game()
    game.players[0].is_down = True
    from conker.melds import Slot, make_meld
    from conker.game import PlacedMeld

    hand = game.players[0].hand
    game.table.append(PlacedMeld(0, make_meld([Slot.natural(c) for c in _any_run(game)])))
    view = game_view(game, 1)
    assert len(view["table"]) == 1
    placed = view["table"][0]
    assert placed["owner"] == 0
    assert placed["owner_name"] == "You"
    assert len(placed["slots"]) >= 3
    assert placed["value"] > 0


def _any_run(game):
    from conker.cards import RANKS

    for suit in "SHDC":
        by_rank = {c.rank: c for c in game.all_cards() if c.suit == suit and not c.is_joker}
        for start in range(len(RANKS) - 2):
            want = RANKS[start : start + 3]
            if all(r in by_rank for r in want):
                return [by_rank[r] for r in want]
    raise AssertionError("no run found in a full deck, which cannot happen")


def test_piles_are_described_by_size_not_contents():
    game = three_player_game()
    view = game_view(game, 0)
    assert view["draw_pile_size"] == len(game.draw_pile)
    assert view["discard_top"] is None
    card = next(c for c in game.players[game.current].hand if not c.is_joker)
    game.discard(game.current, card)
    view = game_view(game, 0)
    assert view["discard_top"]["label"] == str(card)
    assert view["discard_pile_size"] == 1


def test_phase_and_turn_are_plain_strings():
    game = three_player_game()
    view = game_view(game, 0)
    assert view["phase"] == "discard_only"
    assert view["current"] == game.current
    assert view["winner"] is None
    assert view["is_over"] is False


def test_seat_must_exist():
    game = three_player_game()
    with pytest.raises(IndexError):
        game_view(game, 9)
