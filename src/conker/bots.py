"""A simple computer player.

It is not clever. It looks for melds in its hand, goes down when it can reach
41 points, adds to the table when it can, and discards at random. That is
enough to play whole games for the simulator and for the tests that check the
rules engine never loses or duplicates a card.
"""

from __future__ import annotations

from .cards import RANKS, SUITS
from .game import DOWN_VALUE, Game, IllegalMove, Phase
from .melds import RUN, SET, Slot, make_meld, meld_value

RANK_OF_NUMBER = {1: "A", 11: "J", 12: "Q", 13: "K", 14: "A"}


# ----- finding melds in a hand ----


def candidate_melds(hand):
    """Every set and every run of 3 or more, made only of normal cards.

    A set of three is offered as well as the four, because three may be all
    the hand has, and because the four is worth more when it is there.
    """
    naturals = [card for card in hand if not card.is_joker]
    found = []
    for rank in RANKS:
        by_suit = {}
        for card in naturals:
            if card.rank == rank:
                by_suit.setdefault(card.suit, card)
        if len(by_suit) == 4:
            found.append([Slot.natural(card) for card in by_suit.values()])
        if len(by_suit) >= 3:
            found.append([Slot.natural(card) for card in list(by_suit.values())[:3]])
    for suit in SUITS:
        by_rank = {card.rank: card for card in naturals if card.suit == suit}
        for order in (list(RANKS), list(RANKS[1:]) + ["A"]):  # ace low, then ace high
            run = []
            for rank in order + [None]:
                if rank in by_rank:
                    run.append(by_rank[rank])
                    continue
                if len(run) >= 3:
                    found.append([Slot.natural(card) for card in run])
                run = []
    return found


def enough_to_go_down(hand, rng):
    """A random set of separate melds worth 41 or more, or None if the hand has none."""
    candidates = candidate_melds(hand)
    rng.shuffle(candidates)
    chosen, used, total = [], set(), 0
    for spec in candidates:
        ids = {slot.card.id for slot in spec}
        if ids & used:
            continue
        chosen.append(spec)
        used |= ids
        total += meld_value(make_meld(spec))
        if total >= DOWN_VALUE:
            return chosen
    return None


# ----- a bot that tries things and ignores refusals -------------------------------


def try_move(move, *args):
    try:
        move(*args)
        return True
    except IllegalMove:
        return False


def play_what_it_can(game, me, rng):
    player = game.players[me]
    if not player.is_down:
        plan = enough_to_go_down(player.hand, rng)
        if plan:
            try_move(game.lay_melds, me, plan)
    if not player.is_down:
        return
    for spec in candidate_melds(player.hand):
        try_move(game.lay_melds, me, [spec])
    # Add single cards to melds already on the table: either end of a run, or
    # the missing suit of a three of a kind.
    for index in range(len(game.table)):
        for card in list(player.hand):
            if card.is_joker:
                continue
            meld = game.table[index].meld
            if meld.kind == RUN and card.suit != meld.slots[0].suit:
                continue
            if meld.kind == SET and card.rank != meld.slots[0].rank:
                continue
            try_move(game.extend_meld, me, index, [Slot.natural(card)])
    for index in range(len(game.table)):
        for position, slot in enumerate(game.table[index].meld.slots):
            if not slot.card.is_joker:
                continue
            for card in list(player.hand):
                if (card.rank, card.suit) == (slot.rank, slot.suit):
                    try_move(game.swap_joker, me, index, position, card)
                    break
    for joker in [card for card in player.hand if card.is_joker]:
        for index in range(len(game.table)):
            meld = game.table[index].meld
            if meld.kind == SET:
                missing = [s for s in SUITS if s not in {slot.suit for slot in meld.slots}]
                if missing:
                    try_move(game.extend_meld, me, index,
                             [Slot.joker(joker, meld.slots[0].rank, missing[0])])
                continue
            for number in (meld.numbers[-1] + 1, meld.numbers[0] - 1):
                if not 1 <= number <= 14:
                    continue
                rank = RANK_OF_NUMBER.get(number, str(number))
                if try_move(game.extend_meld, me, index, [Slot.joker(joker, rank, meld.slots[0].suit)]):
                    break
            if joker not in player.hand:
                break


def play_turn(game, rng):
    """One turn of the bot. Returns False if it is stuck (it holds only jokers)."""
    me = game.current
    player = game.players[me]
    if game.phase is Phase.DRAW:
        taken = False
        if game.discard_pile and player.is_down and rng.random() < 0.3:
            game.take_discard(me)
            taken = True
        elif game.discard_pile and not player.is_down:
            plan = enough_to_go_down(player.hand + [game.discard_pile[-1]], rng)
            taken = bool(plan) and try_move(game.take_discard, me, plan)
        if not taken:
            game.draw_from_deck(me)
            if game.is_over:
                return True
    if game.phase is Phase.ACTION:
        play_what_it_can(game, me, rng)
    # A joker can go only as the last card, which wins the game.
    choices = [card for card in player.hand if not card.is_joker]
    if not choices and len(player.hand) == 1:
        choices = list(player.hand)
    if not choices:
        return False
    game.discard(me, rng.choice(choices))
    return True
