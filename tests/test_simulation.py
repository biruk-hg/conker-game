"""Play many random games and check the engine never loses or duplicates a card.

The bot (in `conker.bots`) is deliberately simple: it tries moves and ignores
the ones the engine refuses. This tests the engine, not good play. If any rule
has a hole that lets a card vanish or appear twice, a game like this is likely
to find it.
"""

import random

import pytest

from conker.bots import play_turn
from conker.game import Game, Phase

MAX_TURNS = 400


# ----- the test ----------------------------------------------------------------


def check_every_card_is_accounted_for(game, deck_ids):
    cards = game.all_cards()
    assert len(cards) == len(deck_ids), "a card appeared or vanished"
    assert {card.id for card in cards} == deck_ids, "a card was duplicated"
    assert sum(card.is_joker for card in cards) == 2


@pytest.mark.parametrize("seats", [2, 3, 4, 6])
def test_random_games_never_lose_or_duplicate_a_card(seats):
    wins = 0
    for seed in range(15):
        rng = random.Random(seed)
        game = Game.new(seats, rng=rng)
        deck_ids = {card.id for card in game.all_cards()}
        for _ in range(MAX_TURNS):
            if game.is_over or not play_turn(game, rng):
                break
            check_every_card_is_accounted_for(game, deck_ids)
            assert game.phase in (Phase.DRAW, Phase.OVER)
        if game.winner is not None:
            wins += 1
            winner = game.players[game.winner]
            assert winner.hand == []
            assert winner.is_down
    print(f"{seats} seats: {wins} of 15 random games ended with a winner")
