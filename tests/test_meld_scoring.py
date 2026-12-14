import pytest
from helpers import slots

from conker.melds import make_meld, meld_value


@pytest.mark.parametrize(
    "text, value",
    [
        ("5H 6H 7H", 18),
        ("10H JH QH KH", 40),  # one short of going down
        ("JH QH KH AH", 41),  # exactly enough: ace is high next to the king
        ("10H JH QH KH AH", 51),
        ("AH 2H 3H", 6),  # ace is low next to the two
        ("AH 2H 3H 4H", 10),
        ("7H 7S 7D 7C", 28),
        ("KH KS KD KC", 40),
        ("AH AS AD AC", 44),  # aces are 11 in a four of a kind
        ("5H JK=6H 7H", 12),  # a joker is worth 0
        ("AH AS AD JK=AC", 33),
    ],
)
def test_meld_values(text, value):
    assert meld_value(make_meld(slots(text))) == value
