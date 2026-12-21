# ኮንከር (Conker) rules, v0.2

Conker is a turn-based card game. The first player to get rid of every card in their hand wins.

This file is the source of truth. The code and its tests are written to match it.

## Players and decks

- A game has 2 or more seats. A seat can be a person or the computer, so a 1-player game is one person against the computer.
- 1-3 seats use 1 deck, 4-6 seats use 2 decks, 7-9 seats use 3 decks, and so on (one more deck for every 3 seats).
- Every game has exactly 2 jokers, however many decks are in play. One deck is 52 cards plus both jokers (54 cards). With more decks, all jokers are removed and exactly 2 are added back.

## Dealing and turn order

- Shuffle. One random player is dealt 14 cards. Everyone else is dealt 13. The rest of the cards form the draw pile.
- Play goes clockwise.
- The player with 14 cards starts by discarding one card they do not want. They do not draw.

## Card values (used for the 41 check)

| Card | Value |
| --- | --- |
| 2 to 10 | Face value |
| Jack, Queen, King | 10 each |
| Ace | 11 inside a run next to a King (Q-K-A), or inside a set. Otherwise 1 |
| Joker | 0 (it still stands in for any card inside a meld) |

## Melds

A meld is a group of cards laid face-up on the table.

- **Run:** 3 or more consecutive cards of one suit, such as 8-7-6-5-4 of hearts. The order you lay them in does not matter. An Ace can be low (A-2-3) or high (Q-K-A). Runs never wrap around (K-A-2 is not a run).
- **Set:** three or four cards of the same rank, each in a different suit. Three of a kind counts. With several decks in play a hand can hold the same card twice, and two nines of spades are still two nines of spades: a repeated suit does not count.
- **Joker:** stands in for any card in a run or a set. A joker can be discarded only as your last card, which wins the game. At any other time it cannot be thrown away.

## A turn

1. **Draw (always required):** take the top card of the draw pile, or take the top discard if the rules below allow it.
2. **Play (optional):** go down, lay more melds, add to melds on the table, swap jokers.
3. **Discard:** put exactly one card on the discard pile. It may not be a joker unless it is your last card, in which case discarding it wins. Play passes clockwise.

## Taking the top discard

- **Not down yet:** you may take it only by going down right now. Show melds worth 41 or more points in total. If you cannot, draw from the draw pile instead.
- **Already down:** take it freely, any turn.

## Going down

- Show one or more valid melds worth 41 or more points in total. They stay face-up on the table until the game ends.
- After going down you may lay more melds later, but every meld on the table can be extended by any other player who is also down. Extra melds can help your opponents.
- Only players who are down may add cards to melds on the table.
- A run can be extended at either end, as long as it stays a valid run.
- A three of a kind can be grown to four by adding the one suit it is missing. A four of a kind is full.
- A joker on the table can be taken by a player who is down, if they put the real card in its place. They keep the joker.

## Winning

- The game ends the moment a player has no cards left.
- The last card must be a discard. You cannot win by playing your final card to the table.
- The classic winning hand is three runs of 3, one four of a kind, and one final discard (3 + 3 + 3 + 4 + 1 = 14).

## Special cases

- If the draw pile runs out, shuffle the discard pile into a new draw pile. The top discard stays out as the new discard pile.

## Assumptions the engine makes (please confirm)

These came up while writing the code and were not covered by the rules above. Each one is a single small change if it is wrong.

1. The first player's opening turn is discard-only. They cannot go down before their first discard.
2. When you go down to take the top discard, the card you take may be one of the cards in the melds you show.
3. The 41 points must come from the melds shown in a single go. Points are not added up across turns.
4. If no card can be drawn (the draw pile is empty and the discard pile has only its top card), the game ends with no winner.
5. A player holding one joker and nothing else discards it and wins. A player holding two jokers and nothing else cannot discard at all, and can only play them onto melds on the table if they are down.
