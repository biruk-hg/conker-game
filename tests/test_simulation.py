"""Play many random games and check the engine never loses or duplicates a card.

The bot is deliberately simple: it tries moves and ignores the ones the engine
refuses. This tests the engine, not good play. If any rule has a hole that lets
a card vanish or appear twice, a game like this is likely to find it.
"""

import random

import pytest

from conker.cards import RANKS, SUITS
from conker.game import Game, IllegalMove, Phase
from conker.melds import RUN, Slot, make_meld, meld_value

MAX_TURNS = 400
RANK_OF_NUMBER = {1: "A", 11: "J", 12: "Q", 13: "K", 14: "A"}


# ----- finding melds in a hand (test-only; the real computer opponent comes later) ----


def candidate_melds(hand):
    """Every four of a kind and every run of 3 or more made only of normal cards."""
    naturals = [card for card in hand if not card.is_joker]
    found = []
    for rank in RANKS:
        by_suit = {}
        for card in naturals:
            if card.rank == rank:
                by_suit.setdefault(card.suit, card)
        if len(by_suit) == 4:
            found.append([Slot.natural(card) for card in by_suit.values()])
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
        if total >= 41:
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
    for index in range(len(game.table)):
        for card in list(player.hand):
            meld = game.table[index].meld
            if card.is_joker or meld.kind != RUN or card.suit != meld.slots[0].suit:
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
            if meld.kind != RUN:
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
    choices = [card for card in player.hand if not card.is_joker]
    if not choices:
        return False
    game.discard(me, rng.choice(choices))
    return True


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
