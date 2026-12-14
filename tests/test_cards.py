import random
from collections import Counter

import pytest

from conker.cards import MAX_PLAYERS, MIN_PLAYERS, Card, build_deck, decks_needed, shuffled
from conker.notation import parse_card


@pytest.mark.parametrize(
    "players, decks",
    [(2, 1), (3, 1), (4, 2), (6, 2), (7, 3), (9, 3), (10, 4)],
)
def test_one_deck_for_every_three_players(players, decks):
    assert decks_needed(players) == decks


def test_one_deck_is_52_cards_plus_two_jokers():
    deck = build_deck(3)
    assert len(deck) == 54
    assert sum(card.is_joker for card in deck) == 2


def test_extra_decks_never_add_extra_jokers():
    deck = build_deck(4)
    assert len(deck) == 2 * 52 + 2
    assert sum(card.is_joker for card in deck) == 2


def test_every_card_has_its_own_id():
    deck = build_deck(7)
    assert len({card.id for card in deck}) == len(deck)


def test_each_real_card_appears_once_per_deck():
    counts = Counter((card.rank, card.suit) for card in build_deck(4) if not card.is_joker)
    assert len(counts) == 52
    assert set(counts.values()) == {2}


@pytest.mark.parametrize("bad", [0, MIN_PLAYERS - 1, MAX_PLAYERS + 1])
def test_player_count_must_be_in_range(bad):
    with pytest.raises(ValueError):
        build_deck(bad)


def test_shuffle_keeps_the_same_cards_and_leaves_the_original_alone():
    deck = build_deck(3)
    original = list(deck)
    mixed = shuffled(deck, random.Random(1))
    assert deck == original
    assert sorted(mixed, key=lambda card: card.id) == original
    assert mixed != original


def test_same_seed_gives_the_same_shuffle():
    deck = build_deck(3)
    first = shuffled(deck, random.Random(42))
    second = shuffled(deck, random.Random(42))
    assert first == second


def test_a_joker_has_no_suit():
    with pytest.raises(ValueError):
        Card(1, "JOKER", "H")


def test_a_real_card_needs_a_real_rank_and_suit():
    with pytest.raises(ValueError):
        Card(1, "11", "H")
    with pytest.raises(ValueError):
        Card(1, "7", None)


def test_cards_print_the_way_you_would_write_them():
    assert str(parse_card("10h", 1)) == "10H"
    assert str(parse_card("as", 2)) == "AS"
    assert str(parse_card("jk", 3)) == "JK"


@pytest.mark.parametrize("bad", ["1H", "7X", "", "H", "JKH"])
def test_unreadable_cards_are_rejected(bad):
    with pytest.raises(ValueError):
        parse_card(bad, 1)
