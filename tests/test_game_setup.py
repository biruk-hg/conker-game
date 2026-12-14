import random

import pytest
from game_helpers import empty_game, give
from helpers import cards

from conker.game import Game, IllegalMove, Phase


def test_new_game_deals_13_cards_and_14_to_the_starter():
    game = Game.new(3, rng=random.Random(7))
    assert sorted(len(player.hand) for player in game.players) == [13, 13, 14]
    assert len(game.players[game.current].hand) == 14
    assert len(game.draw_pile) == 54 - 40
    assert game.discard_pile == []
    assert game.phase is Phase.DISCARD_ONLY


def test_four_players_use_two_decks_and_only_two_jokers():
    game = Game.new(4, rng=random.Random(1))
    everything = game.all_cards()
    assert len(everything) == 106
    assert sum(card.is_joker for card in everything) == 2
    assert len({card.id for card in everything}) == 106


def test_the_same_seed_deals_the_same_game():
    def hands(game):
        return [[str(card) for card in player.hand] for player in game.players]

    assert hands(Game.new(3, rng=random.Random(5))) == hands(Game.new(3, rng=random.Random(5)))


def test_player_names_default_and_can_be_given():
    assert [p.name for p in Game.new(2).players] == ["Player 1", "Player 2"]
    assert [p.name for p in Game.new(2, names=["Abe", "Beth"]).players] == ["Abe", "Beth"]
    with pytest.raises(ValueError):
        Game.new(3, names=["Abe"])


def test_the_starter_may_only_discard_on_their_first_turn():
    game = Game.new(3, rng=random.Random(3))
    starter = game.current
    with pytest.raises(IllegalMove):
        game.draw_from_deck(starter)
    card = next(card for card in game.players[starter].hand if not card.is_joker)
    game.discard(starter, card)
    assert game.discard_pile == [card]
    assert game.current == (starter + 1) % 3
    assert game.phase is Phase.DRAW


def test_play_passes_clockwise_and_wraps_to_the_first_seat():
    game = empty_game(3, current=2, phase=Phase.ACTION)
    five, six = give(game, 2, "5H 6H")
    game.discard(2, five)
    assert game.current == 0
    assert game.phase is Phase.DRAW


def test_you_cannot_act_out_of_turn():
    game = empty_game(3, current=0, phase=Phase.ACTION)
    (five,) = give(game, 1, "5H")
    with pytest.raises(IllegalMove, match="not your turn"):
        game.discard(1, five)


def test_you_cannot_discard_before_drawing():
    game = empty_game(3, current=0, phase=Phase.DRAW)
    (five,) = give(game, 0, "5H")
    with pytest.raises(IllegalMove, match="cannot do that now"):
        game.discard(0, five)


def test_you_can_only_discard_a_card_you_hold():
    game = empty_game(3, phase=Phase.ACTION)
    give(game, 0, "5H")
    (stranger,) = cards("9S")
    with pytest.raises(IllegalMove, match="do not hold"):
        game.discard(0, stranger)


def test_a_joker_can_never_be_discarded():
    game = empty_game(3, phase=Phase.ACTION)
    joker, _ = give(game, 0, "JK 5H")
    with pytest.raises(IllegalMove, match="joker"):
        game.discard(0, joker)


def test_drawing_takes_the_top_card_of_the_deck():
    game = empty_game()
    game.draw_pile = cards("2C 3C 4C")
    drawn = game.draw_from_deck(0)
    assert str(drawn) == "4C"
    assert game.players[0].hand == [drawn]
    assert len(game.draw_pile) == 2
    assert game.phase is Phase.ACTION


def test_you_cannot_draw_twice_in_a_turn():
    game = empty_game()
    game.draw_pile = cards("2C 3C 4C")
    game.draw_from_deck(0)
    with pytest.raises(IllegalMove, match="cannot do that now"):
        game.draw_from_deck(0)


def test_an_empty_deck_is_refilled_from_the_discards_but_the_top_discard_stays():
    game = empty_game()
    game.rng = random.Random(0)
    game.discard_pile = cards("2C 3C 4C 5C")
    top = game.discard_pile[-1]
    drawn = game.draw_from_deck(0)
    assert game.discard_pile == [top]
    assert drawn is not top
    assert len(game.draw_pile) == 2
    assert top not in game.players[0].hand


def test_if_nothing_can_be_drawn_the_game_ends_with_no_winner():
    game = empty_game()
    game.discard_pile = cards("2C")
    assert game.draw_from_deck(0) is None
    assert game.is_over
    assert game.winner is None


def test_discarding_your_last_card_wins_and_ends_the_game():
    game = empty_game(3, phase=Phase.ACTION)
    (five,) = give(game, 0, "5H")
    game.players[0].is_down = True
    game.discard(0, five)
    assert game.winner == 0
    assert game.is_over
    with pytest.raises(IllegalMove, match="over"):
        game.draw_from_deck(1)
