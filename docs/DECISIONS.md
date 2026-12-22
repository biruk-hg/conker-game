# Decision log

Why the code looks the way it does. Each entry says what was decided, why, and what else was considered. Newest at the bottom.

Entries marked **[confirm]** are guesses about your rules. They are also listed at the end of [RULES.md](RULES.md).

## D1. The engine is plain Python with no web code in it

```
   browser  <-->  web server  <-->  ENGINE (rules only)
                                      no network, no database, no screen
```

- **Decision:** everything in `src/conker/` only knows the rules. It never touches the network, a database or the screen.
- **Why:** rules are the part that must be exactly right, and they are easiest to test when nothing else is mixed in. The same engine can later serve the web server, the computer opponent and the tests.
- **Considered:** writing the rules inside the web server. That makes every rule test need a running server, which is slow and fragile.

## D2. Tests come first, and the history shows it

- **Decision:** for each feature there are two commits. A `test:` commit with tests that fail, then a `feat:` commit that makes them pass.
- **Why:** a test that has never failed has not proved anything. Writing it first forces me to decide what "correct" means before I write the code.
- **How to see it:** `git log --oneline` and look for the `test:` then `feat:` pairs.

## D3. Three modules, each answering one question

```
 cards.py   "What is a card, and what does a deck hold?"
    |
 melds.py   "Is this group of cards a legal run or four of a kind? What is it worth?"
    |
 game.py    "Whose turn is it, and is this move allowed?"
```

- **Decision:** each file only depends on the ones above it. `cards.py` knows nothing about melds. `melds.py` knows nothing about turns.
- **Why:** when a rule is wrong you know which file to open.

## D4. Every card has its own id

- **Decision:** a `Card` is `(id, rank, suit)`, and the id is unique across the whole game.
- **Why:** with 2 decks there are two 7 of hearts. If cards were only `(rank, suit)`, the engine could not tell which physical card you mean, and "remove this card from the hand" would be ambiguous. The web page will also send card ids, not names.
- **Considered:** counting copies (`7H x2`). That works for hands but gets awkward on the table.

## D5. Always exactly 2 jokers, and one deck per 3 seats

```
 seats   decks   cards
  2-3      1      52 + 2 jokers  = 54
  4-6      2     104 + 2 jokers  = 106
  7-9      3     156 + 2 jokers  = 158
```

- **Decision:** `decks = ceil(seats / 3)` and the jokers are always added as a separate pair of 2.
- **Why:** this is the rule you gave: remove all jokers when there are several decks, then add back only 2. Building the jokers separately means that rule is one line instead of a special case.

## D6. A game has 2 to 12 seats

- **Decision:** the engine refuses fewer than 2 seats or more than 12.
- **Why:** your 1-player game is you against the computer, and the computer takes a seat, so the engine always sees at least 2. The upper limit of 12 is a sanity limit, not one of your rules. It is one constant (`MAX_PLAYERS`) if you want it different.
- **Note:** this treats the computer as a seat when counting decks.

## D7. A joker says what it stands for

```
   Slot = the physical card  +  the card it counts as

   5H     ->  Slot(5H, "5", "H")            counts as itself
   JK     ->  Slot(JK, "6", "H")            a joker standing for the 6 of hearts
```

- **Decision:** melds are built from `Slot`s, not bare cards. A joker's slot names the rank and suit it stands for.
- **Why:** the engine has to know what the joker is pretending to be. It needs that to check the meld is legal and to check a swap later: only the real 6 of hearts can replace a joker that stands for the 6 of hearts.
- **Considered:** letting the engine guess where the joker goes. A joker next to a gap could be several cards, so guessing would silently pick one for the player.

## D8. Melds sort themselves, so order does not matter

- **Decision:** `make_meld` sorts a run low to high. It tries the ace as low (1), then as high (14), and keeps whichever makes the cards consecutive.
- **Why:** you told me the order cards are laid in does not matter (8-7-6-5-4 is fine). Sorting also means the ace rule falls out for free: A-2-3 and Q-K-A work, and K-A-2 cannot, because no choice of ace makes it consecutive.
- **Bonus:** adding a card to a run later needs no "which end?" input. The bigger group is simply sorted and checked again.

## D9. One function decides what is legal

- **Decision:** `make_meld` either returns a valid `Meld` or raises `InvalidMeld`. Nothing else builds a `Meld`.
- **Why:** if a `Meld` object exists, it is legal. Later code never has to re-check. This is the "parse, don't validate" idea: do the checking once at the door.

## D10. An ace is worth 11 or 1 depending on where it sits

```
   J  Q  K  A      ace is HIGH (after the king)    ->  10 + 10 + 10 + 11 = 41
   A  2  3         ace is LOW  (before the two)    ->   1 +  2 +  3     =  6
   A  A  A  A      four of a kind                  ->  11 x 4            = 44
```

- **Decision:** in a run, the ace is 11 if it is at the high end and 1 if it is at the low end. In a four of a kind it is always 11.
- **Why:** this is your rule (11 when paired with K, Q or J or in a four of a kind, otherwise 1). In a run an ace can only be next to a king when it is at the high end, so "high end" and "paired with a king" mean the same thing.
- **Edge cases the tests pin down:** `JH QH KH AH` is exactly 41 and `10H JH QH KH` is 40. That is where "41 or more" matters.

## D11. A joker is worth 0 points

- **Decision:** a joker counts as 0 toward the 41 check, but still fills a spot in a run or four of a kind.
- **Why:** you answered "no" to "can a joker count toward the 41?" and I read that as 0. It also stops a player from reaching 41 mostly with wild cards.
- **Change it:** one line in `meld_value`.

## D12. Extending a run means checking the bigger run again

- **Decision:** `extend_meld` joins the new cards onto the old ones and calls `make_meld` on the result. It has no rules of its own.
- **Why:** every way to break a run (a gap, a wrong suit, an ace wrapping around) is already caught by `make_meld`. A second set of rules would have to be kept in step with the first.
- **Also:** melds never change in place. A new `Meld` is returned and the old one is untouched, so a failed move cannot leave a half-changed meld behind.

## D13. A turn is a small state machine

```
   DISCARD_ONLY  (starter's first turn)
        |
        v               +---------------------------+
      DRAW  ----------> ACTION                      |
        ^   take a card   | play melds, extend, swap |
        |                 v                          |
        +------------  discard  -------------------->+ (hand empty? -> OVER)
```

- **Decision:** the game always sits in one phase: `DISCARD_ONLY`, `DRAW`, `ACTION` or `OVER`. Each move says which phases it is allowed in.
- **Why:** "draw is always required first, discard is always last" becomes one check (`_check_turn`) instead of flags scattered through the code. It also gives the web page a simple answer to "what can this player do right now?".

## D14. Every move names the player making it

- **Decision:** `game.discard(player, card)`, not `game.discard(card)`.
- **Why:** the engine itself refuses moves from the wrong seat. Later, when a web server sits in front of it, nobody can cheat by sending a request for someone else's turn. Enforcing the rules in the engine means the server cannot forget to.

## D15. The random generator is passed in

- **Decision:** `Game.new(3, rng=random.Random(42))` deals the same game every time. If you pass nothing, it is random.
- **Why:** tests need reproducible games. It will also let a finished game be replayed move by move later.

## D16. The starter's first turn is discard-only  **[confirm]**

- **Decision:** the player dealt 14 cards only discards on their first turn. They cannot go down first.
- **Why:** you said they start "by getting rid of a card". Allowing a go-down on turn one is possible but unusual, and it is easy to allow later.

## D17. Reshuffling and the empty-deck edge case  **[confirm]**

- **Decision:** when the draw pile runs out, the discards are shuffled into a new draw pile, and the top discard stays as the new discard pile. If that leaves nothing to draw, the game ends with no winner.
- **Why:** the top-card rule is your answer. The "no winner" ending is only for the rare case where every spare card is on the table. Without it the game would hang forever, and a server would hang with it.

## D18. Check everything first, then change the game

```
   move arrives
       |
   1. is it your turn, right step?      \
   2. are the melds legal?               } all checks, NO changes yet
   3. do you hold those cards?           }
   4. is there enough value (41)?       /
       |
   5. only now: move the cards
```

- **Decision:** every move does all its checking before it touches the game. If any check fails, an `IllegalMove` is raised and nothing has changed.
- **Why:** a half-finished move is the worst kind of bug. If a player's hand lost three cards and then the move failed, the game would be broken for everyone. The tests prove it by taking a snapshot before a refused move and checking it is identical afterwards.

## D19. The taken discard may be part of the melds you show  **[confirm]**

- **Decision:** when you go down to take the discard, the taken card is added to your hand first, so the melds you show may use it.
- **Why:** you said the taken card does not have to be part of the melds. I read that as "optional", not "forbidden". Letting you use it is also how most rummy-style games work. If your family rule is that it must stay in your hand, it is a small change in `take_discard`.

## D20. The 41 points are counted in one go  **[confirm]**

- **Decision:** the melds you show when you first go down must be worth 41 or more together. Smaller melds from earlier turns do not add up.
- **Why:** your words were "the cards they reveal must add up to 41". After you are down, any legal meld is allowed whatever it is worth.

## D21. Always keep a card to discard

- **Decision:** after playing cards, your hand must still hold at least one non-joker card. The check is part of every move that removes cards.
- **Why:** you told me the last card must be a discard and a joker can never be discarded. If the engine let you play your last card, the game could end without a discard. Checking after every move keeps that impossible.

## D22. Table plays are open to every player who is down

```
   table:   [5H 6H 7H]  laid by Beth      Abe is down  ->  Abe may add 8H
                                          Cy is NOT down -> Cy may not
```

- **Decision:** `extend_meld` and `swap_joker` work on any meld on the table, whoever laid it, as long as the player acting is down. The meld stays labelled with the player who laid it.
- **Why:** that is your rule, including the part that makes laying extra melds a risk: your own melds can help your opponents.

## D23. A joker swap gives you the joker

- **Decision:** when you swap, the real card goes onto the table and the joker comes into your hand. The swap function returns the joker so it can be played straight away.
- **Why:** a joker is valuable (it can fill any gap), and you told me the swapper takes it. One test plays the freed joker onto a run in the same turn.

## D24. One shared check for "do you hold these cards?"

- **Decision:** going down, extending and swapping all call the same `_require_held` helper.
- **Why:** this rule has to be identical everywhere. When I added extend and swap, I moved the check out of the going-down code into a shared helper (the tests that already existed guarded against breaking it). This kind of tidy-up is called a refactor.

## D25. Play hundreds of random games as a safety net

```
   bot: draw -> try to go down -> extend -> swap jokers -> discard
        ^                                                    |
        +----------------- repeat until someone wins --------+
   after EVERY turn:  all cards present exactly once?  jokers still 2?
```

- **Decision:** a test plays seeded random games with a simple bot. After every turn it checks that no card vanished or was duplicated.
- **Why:** hand-written tests only cover the situations I thought of. Random games wander into combinations nobody planned (two jokers on the table, a reshuffle in the middle of a game). If the engine has a hole, this is where it shows.
- **How I know it does its job:** a one-off probe of 400 games counted the moves that succeeded: about 700 go-downs, 4,300 extensions, 370 joker swaps, 4,900 discard pickups, and every game ended with a winner.
- **Limit:** the bot plays badly on purpose. It tests the engine, not strategy. The real computer opponent comes in Phase 4.

## D26. Known gap: a hand of only jokers  **[partly settled by D36]**

- **The case:** if a player holds only jokers (both of them), they cannot discard, because a joker can never be discarded. If they are down they can play jokers onto runs on the table. If they are not down, they are stuck.
- **What the engine does today:** nothing special. The player's discard is refused with a clear message. The 400 simulated games never reached this state because the bot plays its jokers.
- **Settled since:** a single joker is now a legal discard and wins the game (D36). Two jokers and nothing else is still stuck, and still needs your ruling: pass the turn, or allow one joker to be discarded without winning?

## D27. The bot moved out of the tests and into the package

- **The problem:** the random-game test contained a small computer player. The simulator needed the same player, and tests are not meant to be imported by real code.
- **The decision:** the player moved to `src/conker/bots.py` unchanged, and the test imports it from there.
- **Why:** anything two parts of the project both need is production code, not test code. The move was committed on its own, with no behaviour change, so the commit is easy to read: the diff is a file rename plus two import lines.

## D28. The simulator narrates by wrapping the game, not by changing it

- **The problem:** to print "Abe draws 7H" I need to know what Abe drew. The `Game` object does not announce anything; it just changes.
- **The options:** (a) put `print` calls inside `Game`, (b) have `Game` keep a list of events, (c) wrap `Game` in an object that looks the same from outside but writes a line after each move.
- **The decision:** (c). `NarratedGame` holds a real `Game` and forwards every move to it. Anything it does not define (`is_over`, `players`, `table`) falls through to the real game via `__getattr__`.
- **Why:** the rules engine has one job, and printing is not it. Option (a) would put screen code in the rules, which is exactly what the project set out to avoid. Option (b) makes every game carry a log it usually does not want.
- **The nice side effect:** the line is written *after* the move succeeds. A move the engine refuses raises before the line is written, so the transcript only ever says things that really happened.

## D29. The bot is still simple on purpose

- **What the simulator shows:** across 500 games (2, 3, 4, 6 and 8 seats, 100 seeds each) 499 ended with a winner. The one that did not was an 8-seat game that hit the 400-turn cap with 34 cards still in the draw pile.
- **Why that is not an engine bug:** the bot only goes down when it finds 41 points of *complete* melds in its own hand, and it discards at random. With 8 seats and 3 decks, hands get diluted and a bad bot can stall. A human, or a better bot, breaks that up.
- **What it means for later:** the real computer opponent (Phase 4) needs to hold cards towards a meld instead of discarding them blindly. That is a playing-strength problem, not a rules problem.

## D30. The browser is sent a view, not the game

- **The problem:** a `Game` knows every hand. If the server sent a `Game` to the browser, every player could read every other hand out of the browser's network tab, and the game would be pointless.
- **The decision:** `conker/view.py` turns a `Game` into the part of it one seat may see — your hand card by card, the table in full, everyone else as a number, the piles as sizes plus the face-up top discard.
- **Why a separate module:** the engine should not have to think about who is looking. `view.py` has no move code in it at all; it only reads.
- **How it is held in place:** `test_you_never_see_another_hand` walks the whole payload, collects every card id anywhere in it, and fails if any of them is in another player's hand. A field added carelessly later will trip that test.

## D31. The rules are never written twice

- **The problem:** the browser has to show "you have 30 of the 41 points you need" while you are still choosing cards. The obvious way is to add up the points in JavaScript.
- **Why that is a trap:** there would then be two copies of the scoring rules, in two languages. The day one changes and the other does not, the screen lies to the player and the bug is nearly invisible.
- **The decision:** `POST /api/games/{id}/check` builds the melds with the real engine, returns what each is worth, and changes nothing. The browser prints the answer.
- **The cost:** a network round trip every time you set a meld aside. On a card game that is not noticeable, and it buys a guarantee that the screen and the rules can never disagree.

## D32. An illegal move is a 400, not a crash and not a silent fix

- **What happens:** the engine raises `IllegalMove` with a sentence meant for a person ("you need 41 points to go down"). The API turns that into HTTP 400 carrying the same sentence, and the browser shows it.
- **Why it is safe:** the engine validates before it mutates (D-earlier), so a refused move leaves the game exactly as it was. `test_an_illegal_move_changes_nothing` compares the whole view before and after.
- **What is not done:** the server never quietly corrects a bad move into a good one. If the browser asks for something impossible, that is a bug in the browser and it should be visible.

## D33. The computers play inside your request  **[replaced by D40]**

- **The problem:** after you discard, two or three computer players have to take their turns. Doing that in the background means the browser has to poll, or hold a socket open, to find out when it is your turn again.
- **The decision:** the server plays all the computer turns before it answers, so every response hands back a game where it is your turn.
- **Why:** it removes polling, sockets, and the whole class of "the screen is showing a stale game" bug, for a handful of milliseconds of work.
- **When this stops being right:** Phase 3, when there are real people in the other seats. Then the server genuinely cannot finish their turns for them, and a websocket arrives. The move methods do not change; only who calls them.

## D34. Games live in memory, with a limit

- **Today:** a dictionary of game id to game. A restart loses every game in progress.
- **Why that is acceptable now:** a database is Phase 3 work, and it would be designed around rooms and real players, which do not exist yet. Building it now would mean building it twice.
- **The limit:** 500 games, oldest dropped first. Without a ceiling, anyone could press Deal in a loop until the machine ran out of memory. That is a one-line fix today and an incident later.
- **The symptom to expect:** a game id that has been dropped answers 404 with "start a new one", which is what the browser already handles.

## D35. The design came from the game, not from a template

- **The surface:** a deep pine green with a faint woven texture, not casino felt. This game came off a family table.
- **The accent:** one amber, and it means exactly two things — it is your turn, or this is what you have picked up. Nothing is amber for decoration.
- **The wordmark:** ኮንከር in Noto Serif Ethiopic, which is the typeface that exists for that script.
- **The one piece of motion:** the deal. Everything else moves only in answer to a click, and all of it stops if the browser asks for reduced motion.
- **A bug the design review found:** at 390px wide the title screen was still on the page underneath the table. `[hidden]` sets `display: none`, but any class with its own `display` beats it. The fix is one rule; the lesson is that the layout has to be looked at on a phone, not reasoned about.

## D36. A joker can be discarded, but only to win

- **The rule before:** a joker could never be discarded. That is what you told me first, and it is how the engine was built.
- **What it broke:** a player who had laid everything else and was holding a single joker had won in every sense except the one the rules recognise. They could not discard, so they could not finish. The game had no way to end.
- **The rule now:** a joker may be discarded when it is the last card in your hand, so the discard ends the game. At every other moment it still cannot be thrown away, and the refusal says so: *"a joker can only be discarded as your last card, to win the game."*
- **What this also changed:** `_require_discardable` used to insist the hand keep a card that is not a joker. It now allows a hand to be left holding exactly one joker, because that joker is a legal discard.
- **What it did not fix:** two jokers and nothing else. Neither one is the last card, so neither can go. This replaces D26 but does not close it — see the question at the end of that entry.

## D37. Your hand is yours to arrange

- **What you asked for:** to move the cards about as if you were holding them.
- **How it works:** `state.handOrder` is a list of card ids in the order *you* put them in. Cards you pick up go on the end, cards you play drop out. A "Sort my hand" button puts them back in suit order when the arranging gets away from you.
- **What the server knows about it:** nothing. The order a hand is held in is not part of the game, so it never leaves the browser. That also means it cannot be used to cheat, and it survives every move without a round trip.
- **Two things that were learned the hard way, and are in the comments because they are not obvious:**
  - The drag listeners go on the window, not on the card. Moving a node in the DOM detaches it for an instant, and the browser drops pointer capture when that happens, so a card listening to its own `pointermove` goes deaf the moment it first moves.
  - The move is skipped when the card is already where it belongs. Without that check every `pointermove` rips the card out and puts it straight back, which is what dropped the capture the first time.
- **How a press is told from a drag:** by distance. Under five pixels it is a click and selects the card; over five it is a drag.

## D38. The table is a grid, not a circle

- **The first attempt:** seats were placed on an oval by angle, melds at a smaller radius on the same angle, and anything that collided was nudged apart afterwards.
- **Why it failed:** nudging a group clear of the deck could push it onto a player, and the fix for that pushed it back onto the deck. Written as a loop it oscillated; given more passes it still did not settle on a small screen.
- **What replaced it:** a three-by-three grid. The middle cell holds the deck and the discard. The eight cells round the edge are seats, handed out evenly round the ring so turn order still runs round the table. A player's melds go in that player's own cell, on the side nearer the middle.
- **Why it is better than a cleverer solver:** cells cannot overlap. There is no collision code at all now, and nothing to tune.
- **On a phone** the same markup becomes a single column, one full-width row per player, because the side cells of a grid on a 390px screen are about a hundred pixels wide and cut a long run in half.
- **How it is checked:** a script opens the game at eleven combinations of window size and seat count, plays sixty turns, and asserts that no two things on the table overlap and nothing is cut off. That is cheaper than looking at eleven screenshots, and it will not get bored.

## D39. A set is three or four cards, and the bot had to be told

- **The rule:** three cards of one rank in three different suits is a meld, and it can be grown to four later by anyone who is down. A four of a kind is full.
- **Counted by suit, not by card:** at four seats and up there are two or three decks in play, so a hand can hold the nine of spades twice. Two nines of spades are still two nines of spades, so the check is on the set of suits, not on the number of cards.
- **What this did to the bot, and what it taught:** the simulator started leaving games unfinished, which looked like a rules bug. It was not. The table filled up with three-card sets, and the bot only ever tried to extend *runs*, because until now runs were the only thing that could be extended. A player left holding one odd card could never place it. The bot now tries sets too.
- **What was left over:** a few two- and three-player games still end with nobody able to move. Both players are down to one card that fits nothing, and neither can ever gather the three cards a new meld needs, because every turn ends in a discard. That is a real position, not a broken one — a stronger player would hold a pair back instead of laying everything down the moment it was legal. `test_nearly_every_game_finishes` allows for it rather than pretending it cannot happen.

## D40. The computers play one turn per request

- **The problem you hit:** the computers' moves arrived too fast to see. Cards were simply somewhere else.
- **Why it was like that:** the server played every computer turn inside whichever request you had just sent, so one response carried a whole round. That was a deliberate choice (D33) to avoid polling, and it was wrong for a game people watch.
- **The change:** `POST /advance` plays exactly one computer turn. The browser calls it on a timer, waiting about three quarters of a second plus a wobble, so a round of three does not tick past like a metronome. The name of whoever is thinking is shown while they do it.
- **The bug this uncovered:** a computer holding only jokers could not move, and the old code returned with the turn still belonging to it. Every move the player made after that came back *"it is not your turn"*, with nothing on screen to explain why. A game that nobody can continue is now marked stuck, the log says what happened, and the player is told.
- **This also supersedes D33**, and it is the shape Phase 3 needs: when the other seats hold real people the server genuinely cannot finish their turns, and a websocket replaces the timer. The move methods do not change; only who calls them.

## D41. Melds you set aside stay set aside

- **What was wrong:** every reply from the server emptied the tray. Setting a meld aside and then drawing a card threw the meld straight back into your hand, so melds could only ever be built inside a single half-turn. Going down needs 41 points, which often needs more than one meld, which often needs more than one turn.
- **The cause:** `absorb`, which takes in a reply from the server, reset `staged` to empty along with everything else it resets. It was written when the tray was a scratchpad for one action.
- **The rule now:** the tray empties when you break a meld up, when you press Start over, or when you play it. A meld is dropped automatically if its cards are no longer in your hand, which is exactly what playing it does — so playing needs no special case.
- **The shape of the fix:** `keepWhatIsStillYours` filters the tray against the hand the server just sent, instead of trusting the browser to remember what happened. The server stays the authority; the browser only keeps what the server still agrees you are holding.

## D42. The card you take does not have to be in the meld

- **The bug:** "Take the discard and go down" stayed disabled unless the card being taken was inside one of the melds set aside.
- **Why that was wrong:** the rule is that the discard becomes yours when you take it, and the melds you go down with need only be worth 41. Whether the taken card is among them is your business. The engine had this right (D19); the button did not.
- **Worth noticing:** the engine was correct the whole time, and the rule was enforced twice — once properly, once by accident, in a disabled attribute. A rule written down in two places is a rule that will disagree with itself.

## D43. A card you pick up follows your hand

- **What was wrong:** the dragged card stayed in the row and jumped from slot to slot as the pointer passed each neighbour. It reordered correctly and felt nothing like holding a card.
- **What it does now:** the card leaves the row, follows the pointer, and a dashed gap opens where it will land. The thing you are moving is under your finger and the place it will end up is visible before you commit.
- **One new hazard, and the guard for it:** the computers now play on a timer, so a turn can finish mid-drag and rebuild the row with the held card inside it. `render` returns early while a drag is in progress, and runs once when the card is let go.

## D44. The pile card has to count towards the meld it is going into

- **What was wrong:** the card on the discard pile could not be taken at all when you were not yet down, however good your hand was.
- **Why:** to take it before going down you must go down with melds worth 41, and to use the pile card in one of those melds you pick it up along with cards from your hand. But the button that sets a meld aside counted only the cards from your hand. Two hand cards plus the pile card is a meld of three; the button saw two and never appeared.
- **The lesson in it:** the count and the thing being counted had drifted apart. `pickedInHand` deliberately leaves out the pile card, because a card you have not taken yet cannot be discarded or added to a meld on the table — that part was right. It was being used for a third question, "is this enough for a meld", where the answer is different. The fix is a second function with a name that says which question it answers, not a flag on the first.

## D45. A card you pick up should move the others, not leave a hole

- **What was wrong:** lifting a card left a hole where it had been, and the hole followed the pointer around. Correct, and it felt like nothing.
- **How it behaves now:** lift a card and the rest close the space at once. Move it over the row and a space opens where it would land. Move it away and the row closes again. Let go over the table and the card goes back where it came from, because a card you are holding should never be lost by dropping it in the wrong place.
- **How the sliding is done:** measure where everything is, make the change, measure again, then animate each card from where it was to where it now is. The browser works out the layout and the animation only plays back the difference. It is about twenty lines and it is the whole reason the row feels like it is answering you — the same code without it reads as cards teleporting.
- **It then had to be made to look held.** The first version of this was correct and still read as "the card has disappeared", because a held card sitting at the same height as the row, barely tilted, looks like a card in the row. It now rides forty pixels above your finger, tilted and scaled up, with a shadow falling on the table, and the space waiting for it is a faint outline rather than a dark hole. Nothing about where the card *is* changed; what changed is that you can tell. A screenshot taken in the middle of a drag is what showed this — the counts and the ordering had all been passing.
- **Two things for safety:** when the card is let go the row is rebuilt from the hand the server last sent, so a card cannot go missing even if the dragging goes wrong; and twenty drags released over the table, the move list, off the edge of the window and back where they started lose nothing.
- **Then it was rebuilt again, on the dullest mechanism that works.** The card used to be `position: fixed`, handed to a layer of its own appended to the page body, with a 3D `perspective` on that layer and on the hand. Every one of those is a thing a browser can disagree about: an element with `perspective` becomes the containing block for fixed descendants, and a fixed element inside a 3D context is one of the least reliable corners of CSS. It now never leaves the hand at all — it is taken out of the flow with `position: absolute` and placed against the row it came from, which is the least surprising thing a browser can be asked to do. The lean uses the `perspective()` transform function on the card, so no ancestor needs the property. The hand's section sits above the move list so a card carried that far is still drawn on top.
- **Why rebuilt rather than debugged:** it was reported as disappearing on a machine I cannot reach, and it has never once disappeared on the one I can. Where a fault cannot be reproduced, the honest move is to delete the parts that are known to behave differently between browsers rather than to keep explaining why they should be fine.
- **Then it had to be made to sit under the pointer.** The card is pinned at the place it already occupied, with `offsetLeft` and `offsetTop`, and moved by however far the pointer has moved since you took hold of it. Whatever point was under your finger stays under your finger, by construction — nothing has to work out where in the card you grabbed. The version before this measured the grab against `getBoundingClientRect`, which on a card turned by the fan is the box drawn *around* the turned card and starts further left than the card does. The error changed with how far along the fan the card sat, which is exactly the kind of fault that is obvious to the person using it and invisible in a test that only grabs cards by the middle.
- **And to keep up.** Each frame used to read the row's position back out of the page, which makes the browser work out the layout again sixty times a second while it is also animating. The row's position is now measured once, when the card is picked up.
- **One attempt at that went too far, and is worth keeping a record of.** The card was also switched from being moved with `left` and `top` to being moved with `translate3d`, plus `will-change: transform`. On paper that is the better way round: the browser can shift a thing about without working out the layout again. In Chrome the card then stopped being drawn at all. Everything else kept working — the row closed up, the space opened in the right place, the drop landed correctly — so the card was in the right place and simply never painted. Both of those properties hand an element to the part of the browser that draws layers separately, and that is a part worth staying out of for a card game. It is back to `left` and `top`.
- **How that one was found:** by asking, after three attempts at fixing it from guesses. "It is hidden, the face is not showing" and "the row still closes and the space still opens" between them say that the logic is fine and only the painting is wrong, which is a different fault from the one being chased. The answer was two questions long and worth more than every test run before it.

## D46. How a card should move

Cards are light, stiff pieces of card. Everything here is in service of that one idea, and all of it is CSS and the browser's own animation API — no library.

- **One easing curve, used everywhere:** `cubic-bezier(.22, 1, .36, 1)`. Quick away, slow into place. A card that eases out of the gate as well reads as heavy.
- **The hand is a fan.** Each card is turned a little and the ones towards the ends sit lower, so the row curves. The numbers are deliberately small — about eight degrees at the ends and eleven pixels of drop — because a steep fan photographs well and is miserable to read a rank off. The angle and the drop go out as `--tilt` and `--lift` rather than as a finished transform, so the stylesheet can build on them: the hover lift and the picked-up lift both add to `--lift` instead of overwriting it.
- **Hovering** brings the card straight up, straightens it to zero degrees so it can be read, and leans its two neighbours away to make room. The neighbour on the left is reached with `:has(+ .card:hover)`, which is the only way to style the thing before the hovered one.
- **A dragged card leans into the direction it is being moved** and straightens when it stops — `rotateY` and `rotateX` under a `perspective` on the drag layer. The lean chases the pointer rather than matching it, easing about a fifth of the way each frame, and falls away on its own when the pointer stops. Matching it exactly makes the card twitch on every small movement.
- **A landed card bounces once**, overshooting its scale and turning the last degree or two into line, instead of stopping dead.
- **The deal is flown from the deck**, one card every seventy milliseconds. The deck's position is measured at the time, because it moves with the window, which is why this is in JavaScript and not a CSS keyframe.
- **What was asked for and is not here:** a flip with `preserve-3d` and `backface-visibility`. Nothing in the game turns a card over. The other players' cards are backs from the moment they are dealt, and a card drawn from the deck goes straight into your hand, where it has always been face up. A flip would be an animation of something that does not happen. If a drawn card is ever flown from the deck into the hand, that is the moment for it, and it would be worth having then.

## D47. The card that kept its place in the row

- **What was reported:** a card picked up was not drawn, and the hand was "all over". Four attempts to fix it from guesses all missed, because each one was reasoning from a browser where the fault does not happen.
- **What found it:** a screenshot. Measuring it gave two gaps in the row, both exactly 120 pixels — a 104-pixel card plus the spacing either side — and one of them exactly where the missing card belonged in a sorted hand. A gap the size of a card means the card is *still taking up its slot*. Only `static` or `relative` positioning does that.
- **The cause:** the browser was running an old stylesheet, from before `.card.dragging` took the card out of the row. The JavaScript was current and was setting `left` and `top` for a card it believed was positioned against the hand. Against a `relative` card those are measured from the card's own slot instead, which throws it hundreds of pixels away while its space stays reserved. Reproduced here by deleting that one line: computed position `relative`, a hole left in the row, card drawn far from the pointer. Exactly the screenshot.
- **Two fixes, because there are two faults.**
  - Taking the card out of the row is part of what dragging *is*, so the drag code now sets `position` and `z-index` itself. An inline style cannot fail to arrive and cannot be outranked. Verified by running the fixed code against the old stylesheet: correct.
  - The server now sends `Cache-Control: no-cache` for everything under `/static`, so a browser always asks whether its copy is current before reusing it. It still keeps the file; it just cannot go on using an old one unasked. Without that header the browser picks a lifetime for itself, which is how new JavaScript ends up running against old CSS.
- **The general lesson, which is the one worth keeping:** behaviour that code depends on should not live somewhere the code cannot check. The stylesheet was being trusted to deliver a rule that the drag could not work without, and there was nothing to notice when it did not.
