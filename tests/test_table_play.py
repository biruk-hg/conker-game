import pytest
from game_helpers import empty_game, give, put_on_table, snapshot
from helpers import nat, slots

from conker.game import IllegalMove, Phase
from conker.melds import Slot


def down_player_game(hand_text, table_text="5H 6H 7H"):
    """Player 0 is down and in the play step. Player 1 laid `table_text` earlier."""
    game = empty_game(phase=Phase.ACTION)
    game.players[0].is_down = True
    game.players[1].is_down = True
    hand = give(game, 0, hand_text)
    put_on_table(game, 1, table_text)
    return game, hand


# ----- adding to melds on the table --------------------------------------


def test_a_player_who_is_down_can_extend_someone_elses_run():
    game, hand = down_player_game("8H 2C")
    game.extend_meld(0, 0, nat(hand[:1]))
    assert str(game.table[0].meld) == "5H 6H 7H 8H"
    assert game.table[0].owner == 1  # still belongs to the player who laid it
    assert [str(card) for card in game.players[0].hand] == ["2C"]


def test_a_run_can_be_extended_at_the_low_end_too():
    game, hand = down_player_game("4H 2C")
    game.extend_meld(0, 0, nat(hand[:1]))
    assert str(game.table[0].meld) == "4H 5H 6H 7H"


def test_you_can_add_several_cards_at_once():
    game, hand = down_player_game("8H 9H 2C")
    game.extend_meld(0, 0, nat(hand[:2]))
    assert str(game.table[0].meld) == "5H 6H 7H 8H 9H"


def test_a_player_who_is_not_down_cannot_add_to_the_table():
    game, hand = down_player_game("8H 2C")
    game.players[0].is_down = False
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="go down"):
        game.extend_meld(0, 0, nat(hand[:1]))
    assert snapshot(game) == before


def test_a_card_that_does_not_fit_is_refused_and_nothing_changes():
    game, hand = down_player_game("8S 2C")
    before = snapshot(game)
    with pytest.raises(IllegalMove):
        game.extend_meld(0, 0, nat(hand[:1]))
    assert snapshot(game) == before


def test_you_cannot_add_a_card_you_do_not_hold():
    game, _ = down_player_game("2C 3C")
    stranger = slots("8H")
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="do not hold"):
        game.extend_meld(0, 0, stranger)
    assert snapshot(game) == before


def test_there_must_be_a_meld_at_that_place_on_the_table():
    game, hand = down_player_game("8H 2C")
    with pytest.raises(IllegalMove, match="no such meld"):
        game.extend_meld(0, 5, nat(hand[:1]))


def test_you_cannot_extend_a_four_of_a_kind():
    game, hand = down_player_game("7H 2C", table_text="7S 7D 7C JK=7H")
    with pytest.raises(IllegalMove, match="four of a kind"):
        game.extend_meld(0, 0, nat(hand[:1]))


def test_adding_cards_cannot_leave_you_with_nothing_to_discard():
    game, hand = down_player_game("8H")
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="keep a"):
        game.extend_meld(0, 0, nat(hand))
    assert snapshot(game) == before


# ----- swapping jokers ---------------------------------------------------


def test_swapping_a_joker_puts_the_real_card_on_the_table_and_the_joker_in_your_hand():
    game, hand = down_player_game("6H 2C", table_text="5H JK=6H 7H")
    game.swap_joker(0, 0, 1, hand[0])
    assert str(game.table[0].meld) == "5H 6H 7H"
    mine = game.players[0].hand
    assert len(mine) == 2
    assert any(card.is_joker for card in mine)
    assert hand[0] not in mine


def test_a_player_who_is_not_down_cannot_swap_a_joker():
    game, hand = down_player_game("6H 2C", table_text="5H JK=6H 7H")
    game.players[0].is_down = False
    with pytest.raises(IllegalMove, match="go down"):
        game.swap_joker(0, 0, 1, hand[0])


def test_the_swap_card_must_be_the_one_the_joker_stands_for():
    game, hand = down_player_game("6S 2C", table_text="5H JK=6H 7H")
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="stands for"):
        game.swap_joker(0, 0, 1, hand[0])
    assert snapshot(game) == before


def test_a_swap_cannot_leave_you_holding_only_jokers():
    game, hand = down_player_game("6H", table_text="5H JK=6H 7H")
    before = snapshot(game)
    with pytest.raises(IllegalMove, match="keep a"):
        game.swap_joker(0, 0, 1, hand[0])
    assert snapshot(game) == before


def test_a_joker_won_in_a_swap_can_be_played_straight_away():
    game, hand = down_player_game("6H 8H 2C", table_text="5H JK=6H 7H")
    joker = game.swap_joker(0, 0, 1, hand[0])
    game.extend_meld(0, 0, [Slot.joker(joker, "8", "H")])
    assert str(game.table[0].meld) == "5H 6H 7H JK=8H"


# ----- winning -----------------------------------------------------------


def test_the_classic_winning_hand():
    """Three runs of 3, a four of a kind and one card left to discard (3+3+3+4+1 = 14)."""
    game = empty_game(phase=Phase.ACTION)
    hand = give(game, 0, "2H 3H 4H 8S 9S 10S JD QD KD 7H 7S 7D 7C 9C")
    melds = [nat(hand[0:3]), nat(hand[3:6]), nat(hand[6:9]), nat(hand[9:13])]
    game.lay_melds(0, melds)  # 9 + 27 + 30 + 28 = 94 points
    assert game.players[0].is_down
    assert [str(card) for card in game.players[0].hand] == ["9C"]
    assert game.winner is None
    game.discard(0, hand[13])
    assert game.winner == 0
    assert game.is_over
    assert game.players[0].hand == []


def test_you_cannot_win_by_playing_your_last_card_to_the_table():
    game, hand = down_player_game("8H")
    with pytest.raises(IllegalMove, match="keep a"):
        game.extend_meld(0, 0, nat(hand))
    assert game.winner is None
    assert not game.is_over


def test_nothing_can_be_done_after_the_game_is_over():
    game = empty_game(phase=Phase.ACTION)
    (five,) = give(game, 0, "5H")
    game.discard(0, five)
    assert game.is_over
    with pytest.raises(IllegalMove, match="over"):
        game.lay_melds(1, [])
