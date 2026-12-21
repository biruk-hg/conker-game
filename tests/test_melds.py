import pytest
from helpers import slots

from conker.melds import RUN, SET, InvalidMeld, Slot, make_meld
from conker.notation import parse_card


def meld(text):
    return make_meld(slots(text))


@pytest.mark.parametrize(
    "text",
    [
        "5H 6H 7H",
        "8H 7H 6H 5H 4H",
        "AS 2S 3S",
        "QD KD AD",
        "JC QC KC AC",
        "5H JK=6H 7H",
        "JK=5H 6H 7H",
        "5H 6H JK=7H",
    ],
)
def test_valid_runs(text):
    assert meld(text).kind == RUN


def test_a_run_can_be_laid_in_any_order_and_is_stored_low_to_high():
    assert [slot.rank for slot in meld("8H 4H 6H 5H 7H").slots] == ["4", "5", "6", "7", "8"]


def test_an_ace_is_low_next_to_a_two_and_high_next_to_a_king():
    assert [slot.rank for slot in meld("3S AS 2S").slots] == ["A", "2", "3"]
    assert [slot.rank for slot in meld("AD KD QD").slots] == ["Q", "K", "A"]


@pytest.mark.parametrize(
    "text, reason",
    [
        ("5H 6H", "at least 3"),
        ("5H 6S 7H", "same suit"),
        ("5H 7H 8H", "consecutive"),
        ("KH AH 2H", "consecutive"),
        ("QH KH AH 2H", "consecutive"),
        ("5H 5H 6H 7H", "consecutive"),
        ("5H JK=6S 7H", "same suit"),
        ("5H JK=5H 6H 7H", "consecutive"),
    ],
)
def test_invalid_runs(text, reason):
    with pytest.raises(InvalidMeld, match=reason):
        meld(text)


@pytest.mark.parametrize(
    "text",
    ["7H 7S 7D 7C", "AH AS AD AC", "7H 7S 7D JK=7C", "7H 7S 7D", "7H 7S JK=7C"],
)
def test_valid_sets(text):
    assert meld(text).kind == SET


@pytest.mark.parametrize(
    "text",
    ["7H 7H 7D 7C", "7H 7S 7D JK=7S"],
)
def test_a_set_cannot_repeat_a_suit(text):
    """Three of a kind is legal now, so the old case "7H 7S 7D" moved up to
    the list above. These two repeat a suit, which is still not a set."""
    with pytest.raises(InvalidMeld, match="different suits"):
        meld(text)


def test_a_set_cannot_be_longer_than_four():
    with pytest.raises(InvalidMeld, match="3 or 4 cards"):
        meld("7H 7S 7D 7C JK=7H")


def test_the_same_card_cannot_be_used_twice():
    one = slots("5H")[0]
    with pytest.raises(InvalidMeld, match="twice"):
        make_meld([one, one, one])


def test_a_meld_prints_as_its_cards_low_to_high():
    assert str(meld("7H JK=6H 5H")) == "5H JK=6H 7H"


def test_only_a_joker_may_stand_for_another_card():
    seven = parse_card("7H", 1)
    with pytest.raises(InvalidMeld):
        Slot(seven, "8", "H")


def test_a_joker_must_say_what_it_stands_for():
    with pytest.raises(InvalidMeld):
        Slot.natural(parse_card("JK", 1))


def test_a_normal_card_cannot_be_given_a_joker_slot():
    with pytest.raises(InvalidMeld):
        Slot.joker(parse_card("7H", 1), "8", "H")
