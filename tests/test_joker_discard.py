"""Discarding a joker.

The rule used to be flat: a joker can never be discarded. That left a player
holding a joker as their last card unable to finish a game they had already
won in every other sense.

The rule now is: a joker may be discarded only when it is the last card in
your hand, so the discard ends the game. At every other moment it still
cannot be thrown away.
"""

import pytest

from game_helpers import empty_game, give, put_on_table, snapshot
from helpers import nat

from conker.game import Game, IllegalMove, Phase


def test_a_joker_as_your_last_card_can_be_discarded_and_wins():
    game = empty_game(phase=Phase.ACTION)
    game.players[0].is_down = True
    (joker,) = give(game, 0, "JK")
    game.discard(0, joker)
    assert game.players[0].hand == []
    assert game.winner == 0
    assert game.is_over
    assert game.discard_pile[-1] is joker


def test_a_joker_you_are_not_finishing_on_cannot_be_discarded():
    game = empty_game(phase=Phase.ACTION)
    joker, _ = give(game, 0, "JK 5H")
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="last card"):
        game.discard(0, joker)
    assert snapshot(game) == before


def test_the_refusal_says_what_would_make_it_legal():
    game = empty_game(phase=Phase.ACTION)
    joker, _, _ = give(game, 0, "JK 5H 6H")
    with pytest.raises(IllegalMove) as refused:
        game.discard(0, joker)
    assert "joker" in str(refused.value)
    assert "last card" in str(refused.value)


def test_you_may_now_play_down_to_a_single_joker_and_win_with_it():
    """The whole point: lay everything, be left with the joker, discard it."""
    game = empty_game(phase=Phase.ACTION)
    game.players[0].is_down = True
    run = give(game, 0, "5H 6H 7H")
    (joker,) = give(game, 0, "JK")
    game.lay_melds(0, [nat(run)])
    assert game.players[0].hand == [joker]
    game.discard(0, joker)
    assert game.winner == 0


def test_two_jokers_and_nothing_else_is_still_stuck():
    """Neither joker is the last card, so neither can go. This is a known gap."""
    game = empty_game(phase=Phase.ACTION)
    first, second = give(game, 0, "JK JK")
    for joker in (first, second):
        with pytest.raises(IllegalMove, match="last card"):
            game.discard(0, joker)


def test_laying_melds_may_leave_you_holding_only_a_joker():
    """This used to be refused, because the hand had to keep something to discard."""
    game = empty_game(phase=Phase.ACTION)
    game.players[0].is_down = True
    run = give(game, 0, "9C 10C JC")
    give(game, 0, "JK")
    game.lay_melds(0, [nat(run)])
    assert [card.is_joker for card in game.players[0].hand] == [True]


def test_laying_melds_may_not_leave_you_holding_two_jokers():
    game = empty_game(phase=Phase.ACTION)
    game.players[0].is_down = True
    run = give(game, 0, "9C 10C JC")
    give(game, 0, "JK JK")
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="discard"):
        game.lay_melds(0, [nat(run)])
    assert snapshot(game) == before


def test_a_bot_finishes_a_game_whose_last_card_is_a_joker():
    """The computer player has to know the new rule too, or it stalls on a win."""
    import random

    from conker.bots import play_turn

    game = empty_game(num_players=2, phase=Phase.ACTION)
    game.players[0].is_down = True
    give(game, 0, "JK")
    give(game, 1, "5H 6H")
    assert play_turn(game, random.Random(0)) is True
    assert game.winner == 0
