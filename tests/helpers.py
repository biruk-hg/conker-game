"""Small helpers so tests can write cards as text instead of constructors."""

from itertools import count

from conker.cards import Card
from conker.melds import Slot
from conker.notation import parse_card

_ids = count(1000)


def cards(text: str) -> list[Card]:
    """cards("5H 6H JK") gives three new cards with fresh ids."""
    return [parse_card(token, next(_ids)) for token in text.split()]


def slots(text: str) -> list[Slot]:
    """slots("5H JK=6H 7H"): normal cards, plus a joker standing for the 6 of hearts."""
    result = []
    for token in text.split():
        if "=" in token:
            joker_text, stands_for = token.split("=")
            card = parse_card(joker_text, next(_ids))
            result.append(Slot.joker(card, stands_for[:-1].upper(), stands_for[-1].upper()))
        else:
            result.append(Slot.natural(parse_card(token, next(_ids))))
    return result


def nat(some_cards) -> list[Slot]:
    """Wrap cards you already hold as normal (non-joker) slots."""
    return [Slot.natural(card) for card in some_cards]
