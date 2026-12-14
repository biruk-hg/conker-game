import pytest
from helpers import slots

from conker.melds import InvalidMeld, extend_meld, make_meld, swap_joker
from conker.notation import parse_card


def meld(text):
    return make_meld(slots(text))


def test_extend_a_run_at_the_high_end():
    assert str(extend_meld(meld("5H 6H 7H"), slots("8H"))) == "5H 6H 7H 8H"


def test_extend_a_run_at_the_low_end():
    assert str(extend_meld(meld("5H 6H 7H"), slots("4H"))) == "4H 5H 6H 7H"


def test_extend_with_several_cards_at_once():
    assert str(extend_meld(meld("5H 6H 7H"), slots("8H 9H"))) == "5H 6H 7H 8H 9H"


def test_extend_with_a_high_ace():
    assert str(extend_meld(meld("JH QH KH"), slots("AH"))) == "JH QH KH AH"


def test_extend_with_a_low_ace():
    assert str(extend_meld(meld("2H 3H 4H"), slots("AH"))) == "AH 2H 3H 4H"


def test_a_joker_can_extend_a_run():
    assert str(extend_meld(meld("5H 6H 7H"), slots("JK=8H"))) == "5H 6H 7H JK=8H"


def test_extending_leaves_the_original_meld_unchanged():
    original = meld("5H 6H 7H")
    extend_meld(original, slots("8H"))
    assert str(original) == "5H 6H 7H"


@pytest.mark.parametrize("added", ["9H", "8S", "5H", "2H"])
def test_a_card_that_does_not_continue_the_run_is_refused(added):
    with pytest.raises(InvalidMeld):
        extend_meld(meld("5H 6H 7H"), slots(added))


def test_a_run_cannot_wrap_around_the_ace():
    with pytest.raises(InvalidMeld):
        extend_meld(meld("QH KH AH"), slots("2H"))


def test_a_four_of_a_kind_is_full_and_cannot_be_extended():
    with pytest.raises(InvalidMeld, match="four of a kind"):
        extend_meld(meld("7H 7S 7D 7C"), slots("7H"))


def test_adding_nothing_is_refused():
    with pytest.raises(InvalidMeld, match="nothing"):
        extend_meld(meld("5H 6H 7H"), [])


def test_swap_a_joker_in_a_run_for_the_real_card():
    run = meld("5H JK=6H 7H")
    changed, joker = swap_joker(run, 1, parse_card("6H", 900))
    assert str(changed) == "5H 6H 7H"
    assert joker.is_joker
    assert str(run) == "5H JK=6H 7H"  # the old meld is untouched


@pytest.mark.parametrize("wrong", ["6S", "7H", "5H"])
def test_swap_needs_exactly_the_card_the_joker_stands_for(wrong):
    with pytest.raises(InvalidMeld, match="stands for"):
        swap_joker(meld("5H JK=6H 7H"), 1, parse_card(wrong, 900))


def test_swap_only_works_on_a_joker():
    with pytest.raises(InvalidMeld, match="not a joker"):
        swap_joker(meld("5H JK=6H 7H"), 0, parse_card("5H", 900))


def test_a_joker_cannot_be_swapped_in():
    with pytest.raises(InvalidMeld, match="real card"):
        swap_joker(meld("5H JK=6H 7H"), 1, parse_card("JK", 900))


def test_swap_in_a_four_of_a_kind_needs_the_missing_suit():
    four = meld("7H 7S 7D JK=7C")
    position = next(i for i, slot in enumerate(four.slots) if slot.card.is_joker)
    changed, joker = swap_joker(four, position, parse_card("7C", 900))
    assert str(changed) == "7S 7H 7D 7C"
    assert joker.is_joker
    with pytest.raises(InvalidMeld, match="stands for"):
        swap_joker(four, position, parse_card("7H", 901))


def test_swap_rejects_a_position_that_does_not_exist():
    with pytest.raises(InvalidMeld, match="no such"):
        swap_joker(meld("5H JK=6H 7H"), 9, parse_card("6H", 900))
