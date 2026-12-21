"""Three of a kind.

A set used to mean four cards: one rank in all four suits. Three of a kind is
a meld too, as long as the three cards are in three different suits. Two cards
of the same suit do not make a set, however many decks are in play.

A three of a kind on the table can be grown to four by adding the missing
suit, the same way a run can be extended.
"""

import pytest

from helpers import cards, nat, slots

from conker.melds import RUN, SET, InvalidMeld, Slot, extend_meld, make_meld, meld_value


def test_three_of_one_rank_in_three_suits_is_a_set():
    meld = make_meld(slots("9S 9H 9D"))
    assert meld.kind == SET
    assert len(meld.slots) == 3


def test_four_of_one_rank_still_works():
    meld = make_meld(slots("9S 9H 9D 9C"))
    assert meld.kind == SET
    assert len(meld.slots) == 4


def test_two_cards_of_the_same_suit_do_not_make_a_set():
    """With two decks in play you can hold 9S twice. That is still not a set."""
    first, second, third = cards("9S 9S 9H")
    with pytest.raises(InvalidMeld, match="different suits"):
        make_meld([Slot.natural(first), Slot.natural(second), Slot.natural(third)])


def test_a_set_is_never_longer_than_four():
    first, second, third, fourth, fifth = cards("9S 9H 9D 9C 9S")
    with pytest.raises(InvalidMeld):
        make_meld([Slot.natural(card) for card in (first, second, third, fourth, fifth)])


def test_a_joker_can_stand_in_a_three_of_a_kind():
    joker, nine_spades, nine_hearts = cards("JK 9S 9H")
    meld = make_meld([
        Slot.natural(nine_spades),
        Slot.natural(nine_hearts),
        Slot.joker(joker, "9", "D"),
    ])
    assert meld.kind == SET
    assert meld_value(meld) == 18          # two nines, the joker is worth nothing


def test_a_joker_cannot_stand_for_a_suit_already_in_the_set():
    joker, nine_spades, nine_hearts = cards("JK 9S 9H")
    with pytest.raises(InvalidMeld, match="different suits"):
        make_meld([
            Slot.natural(nine_spades),
            Slot.natural(nine_hearts),
            Slot.joker(joker, "9", "S"),
        ])


def test_three_aces_are_worth_thirty_three():
    """An ace counts 11 in a set, the same as it does in a four of a kind."""
    assert meld_value(make_meld(slots("AS AH AD"))) == 33


def test_three_royals_are_worth_thirty():
    assert meld_value(make_meld(slots("KS KH KD"))) == 30


def test_a_three_of_a_kind_can_be_grown_to_four():
    meld = make_meld(slots("9S 9H 9D"))
    bigger = extend_meld(meld, slots("9C"))
    assert len(bigger.slots) == 4
    assert bigger.kind == SET
    assert len(meld.slots) == 3            # the old meld is untouched


def test_you_cannot_add_a_suit_the_set_already_has():
    meld = make_meld(slots("9S 9H 9D"))
    with pytest.raises(InvalidMeld, match="different suits"):
        extend_meld(meld, slots("9S"))


def test_you_cannot_add_a_different_rank_to_a_set():
    meld = make_meld(slots("9S 9H 9D"))
    with pytest.raises(InvalidMeld):
        extend_meld(meld, slots("8C"))


def test_a_four_of_a_kind_is_full():
    meld = make_meld(slots("9S 9H 9D 9C"))
    with pytest.raises(InvalidMeld, match="already full"):
        extend_meld(meld, slots("9S"))


def test_a_joker_can_be_the_fourth_card_of_a_set():
    meld = make_meld(slots("9S 9H 9D"))
    (joker,) = cards("JK")
    bigger = extend_meld(meld, [Slot.joker(joker, "9", "C")])
    assert len(bigger.slots) == 4
