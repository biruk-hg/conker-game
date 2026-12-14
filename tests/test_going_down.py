import pytest
from game_helpers import empty_game, give, snapshot
from helpers import cards, nat

from conker.game import IllegalMove, Phase

# 13 cards. JH QH KH AH is worth exactly 41.
HAND_41 = "JH QH KH AH 2C 4C 6C 8S 9D 3S 5D 7C 10C"
# 13 cards. 10H JH QH KH is worth 40, one point short.
HAND_40 = "10H JH QH KH 2C 4C 6C 8S 9D 3S 5D 7C 10C"


def test_taking_the_discard_without_going_down_is_refused():
    game = empty_game()
    give(game, 0, HAND_41)
    game.discard_pile = cards("9H")
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="going down"):
        game.take_discard(0)
    assert snapshot(game) == before


def test_going_down_with_40_points_is_not_enough():
    game = empty_game()
    hand = give(game, 0, HAND_40)
    game.discard_pile = cards("9H")
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="41"):
        game.take_discard(0, [nat(hand[:4])])
    assert snapshot(game) == before


def test_going_down_with_exactly_41_points_lets_you_take_the_discard():
    game = empty_game()
    hand = give(game, 0, HAND_41)
    game.discard_pile = cards("9H")
    top = game.discard_pile[-1]
    taken = game.take_discard(0, [nat(hand[:4])])
    me = game.players[0]
    assert taken is top
    assert me.is_down
    assert top in me.hand
    assert len(me.hand) == 13 - 4 + 1
    assert game.discard_pile == []
    assert game.phase is Phase.ACTION
    assert game.table[0].owner == 0
    assert str(game.table[0].meld) == "JH QH KH AH"


def test_the_taken_card_may_be_part_of_the_melds_you_show():
    game = empty_game()
    hand = give(game, 0, "JH QH KH 2C 4C 6C 8S 9D 3S 5D 7C 10C 3H")
    game.discard_pile = cards("AH")
    top = game.discard_pile[-1]
    game.take_discard(0, [nat(hand[:3] + [top])])
    me = game.players[0]
    assert me.is_down
    assert top not in me.hand
    assert len(me.hand) == 13 - 3


def test_you_can_show_several_melds_to_reach_41():
    game = empty_game()
    hand = give(game, 0, "5H 6H 7H 8S 9S 10S 2C 4C 6C 9D 3S 5D 7C")
    game.discard_pile = cards("KD")
    game.take_discard(0, [nat(hand[0:3]), nat(hand[3:6])])  # 18 + 27 = 45
    assert len(game.table) == 2
    assert game.players[0].is_down


def test_a_player_who_is_down_takes_the_discard_freely():
    game = empty_game()
    give(game, 0, "2C 4C")
    game.players[0].is_down = True
    game.discard_pile = cards("9S")
    game.take_discard(0)
    assert [str(card) for card in game.players[0].hand] == ["2C", "4C", "9S"]
    assert game.phase is Phase.ACTION


def test_the_discard_pile_must_have_a_card_to_take():
    game = empty_game()
    give(game, 0, HAND_41)
    with pytest.raises(IllegalMove, match="empty"):
        game.take_discard(0)


def test_you_can_only_take_the_discard_at_the_start_of_your_turn():
    game = empty_game(phase=Phase.ACTION)
    give(game, 0, "2C 4C")
    game.players[0].is_down = True
    game.discard_pile = cards("9S")
    with pytest.raises(IllegalMove, match="cannot do that now"):
        game.take_discard(0)


def test_you_cannot_show_cards_you_do_not_hold():
    game = empty_game()
    give(game, 0, "2C 4C 6C")
    others = give(game, 1, HAND_41)
    game.discard_pile = cards("9H")
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="do not hold"):
        game.take_discard(0, [nat(others[:4])])
    assert snapshot(game) == before


def test_a_card_cannot_be_in_two_melds_at_once():
    game = empty_game()
    hand = give(game, 0, "5H 6H 7H 2C 4C")
    game.discard_pile = cards("9H")
    with pytest.raises(IllegalMove, match="twice"):
        game.take_discard(0, [nat(hand[0:3]), nat(hand[0:3])])


def test_an_illegal_meld_is_refused_with_the_reason():
    game = empty_game()
    hand = give(game, 0, "5H 6H 8H 2C 4C")
    game.discard_pile = cards("9H")
    with pytest.raises(IllegalMove, match="consecutive"):
        game.take_discard(0, [nat(hand[0:3])])


def test_laying_melds_when_not_down_needs_41_points():
    game = empty_game(phase=Phase.ACTION)
    hand = give(game, 0, "5H 6H 7H 2C")
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="41"):
        game.lay_melds(0, [nat(hand[:3])])
    assert snapshot(game) == before


def test_going_down_in_the_play_step_after_drawing_from_the_deck():
    game = empty_game(phase=Phase.ACTION)
    hand = give(game, 0, HAND_41)
    game.lay_melds(0, [nat(hand[:4])])
    assert game.players[0].is_down
    assert len(game.players[0].hand) == 9
    assert len(game.table) == 1


def test_a_player_who_is_down_can_lay_more_melds_of_any_value():
    game = empty_game(phase=Phase.ACTION)
    hand = give(game, 0, "5H 6H 7H 2C 9S")
    game.players[0].is_down = True
    game.lay_melds(0, [nat(hand[:3])])  # only 18 points, and that is fine now
    assert len(game.table) == 1
    assert len(game.players[0].hand) == 2


def test_the_41_points_must_come_from_one_go_not_from_several_turns():
    game = empty_game(phase=Phase.ACTION)
    hand = give(game, 0, "5H 6H 7H 8S 9S 10S 2C")
    with pytest.raises(IllegalMove, match="41"):
        game.lay_melds(0, [nat(hand[0:3])])  # 18
    assert not game.players[0].is_down


def test_you_must_keep_a_card_to_discard():
    game = empty_game(phase=Phase.ACTION)
    hand = give(game, 0, "JH QH KH AH")
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="keep a"):
        game.lay_melds(0, [nat(hand)])
    assert snapshot(game) == before


def test_you_may_be_left_holding_one_joker():
    """A joker is discardable as your last card, so being left with one is fine.

    This test used to assert the opposite. The rule changed: see
    tests/test_joker_discard.py.
    """
    game = empty_game(phase=Phase.ACTION)
    hand = give(game, 0, "JH QH KH AH JK")
    game.lay_melds(0, [nat(hand[:4])])
    assert [card.is_joker for card in game.players[0].hand] == [True]


def test_you_may_not_be_left_holding_two_jokers():
    game = empty_game(phase=Phase.ACTION)
    hand = give(game, 0, "JH QH KH AH JK JK")
    with pytest.raises(IllegalMove, match="keep a"):
        game.lay_melds(0, [nat(hand[:4])])


def test_laying_no_melds_is_refused():
    game = empty_game(phase=Phase.ACTION)
    give(game, 0, HAND_41)
    with pytest.raises(IllegalMove, match="no melds"):
        game.lay_melds(0, [])
