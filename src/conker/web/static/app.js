/* ኮንከር — the browser half.
 *
 * This file knows how to draw a table and how to ask the server to do things.
 * It does not know the rules. It never decides whether a meld is legal or what
 * it is worth; it asks `/check` and it reads the server's answer. If this file
 * and the server ever disagree, the server is right, because the server is the
 * only place the rules are written down.
 */

'use strict';

const RANKS = ['A', '2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K'];

/* How long a computer appears to think before it moves. Without this its turn
 * lands in a few milliseconds and you never see it happen: cards simply are
 * somewhere else. The wobble is there so a round of three does not tick past
 * like a metronome. */
const THINKING_MS = 750;
const THINKING_WOBBLE_MS = 450;
const PIPS = { S: '♠', H: '♥', D: '♦', C: '♣' };
const SUIT_NAMES = { S: 'spades', H: 'hearts', D: 'diamonds', C: 'clubs' };
const RED = ['H', 'D'];

const state = {
  gameId: null,
  turnLoop: 0,          // counts up, so an abandoned game's timer does nothing
  view: null,
  log: [],
  players: 3,
  picked: new Set(),     // card ids you have lifted out of your hand
  jokerRoles: new Map(), // card id -> { rank, suit }, what a picked joker stands for
  staged: [],            // melds you are holding, ready to go down with
  dragging: false,       // true while a card is off the row, following the pointer
  handOrder: [],         // the order you have put your own cards in
  stagedInfo: null       // the server's verdict on the staged melds
};

const $ = (id) => document.getElementById(id);

/* ───────────────── talking to the server ───────────────── */

async function send(path, body) {
  const options = body === undefined
    ? {}
    : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
  const response = await fetch(path, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `Something went wrong (${response.status}).`);
  }
  return data;
}

function absorb(data) {
  state.view = data.view;   // state.handOrder survives: the order is yours, not the server's
  state.log = data.log || [];
  state.picked.clear();
  keepWhatIsStillYours();
  render();
  if (state.staged.length > 0) scoreStaged();
  letTheComputersPlay();
}

/* Melds you have set aside stay set aside.
 *
 * They used to be swept away by every reply from the server, which meant that
 * putting a meld in the tray and then drawing a card threw the meld back into
 * your hand. The tray now empties only when you break a meld up yourself or
 * when you play it — and a meld is dropped here if its cards have left your
 * hand, which is exactly what playing it does.
 */
function keepWhatIsStillYours() {
  const held = new Set(state.view.you.hand.map((card) => card.id));
  state.staged = state.staged.filter((spec) => spec.every((slot) => held.has(slot.card_id)));
  for (const id of [...state.jokerRoles.keys()]) {
    if (!held.has(id)) state.jokerRoles.delete(id);
  }
  if (state.staged.length === 0) state.stagedInfo = null;
}

function pause(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/* Each computer turn is its own request, with a pause in front of it, so you
 * watch them play one after another instead of being handed the finished
 * round. `turnLoop` is bumped whenever a new game starts, which stops a timer
 * left over from the last one from quietly carrying on. */
async function letTheComputersPlay() {
  const loop = state.turnLoop;
  while (
    state.turnLoop === loop
    && state.view
    && !state.view.your_turn
    && !state.view.is_over
    && !state.view.stuck
  ) {
    await pause(THINKING_MS + Math.random() * THINKING_WOBBLE_MS);
    if (state.turnLoop !== loop) return;
    let data;
    try {
      data = await send(`/api/games/${state.gameId}/advance`, {});   // a body makes it a POST
    } catch (problem) {
      say(problem.message, true);
      return;
    }
    if (state.turnLoop !== loop) return;
    state.view = data.view;
    state.log = data.log || [];
    render();
    if (!data.advanced) return;
  }
}

/* ───────────────── drawing cards ───────────────── */

function cardElement(card, { standsFor } = {}) {
  const element = document.createElement('div');
  element.className = 'card';
  element.dataset.id = card.id;
  if (card.is_joker) {
    element.classList.add('joker');
    element.innerHTML = `<span class="rank">JK</span><span class="pip">★</span>`;
    if (standsFor) {
      const note = document.createElement('span');
      note.className = 'stands';
      note.textContent = `${standsFor.rank}${PIPS[standsFor.suit]}`;
      element.append(note);
    }
    element.setAttribute('aria-label', standsFor
      ? `Joker, standing for the ${standsFor.rank} of ${SUIT_NAMES[standsFor.suit]}`
      : 'Joker');
    return element;
  }
  if (RED.includes(card.suit)) element.classList.add('red');
  element.innerHTML = `<span class="rank">${card.rank}</span><span class="pip">${PIPS[card.suit]}</span>`;
  element.setAttribute('aria-label', `${card.rank} of ${SUIT_NAMES[card.suit]}`);
  return element;
}

/* ───────────────── the parts of the screen ───────────────── */

/* Where everybody sits.
 *
 * The felt is a three-by-three grid. The deck and discard hold the middle; the
 * eight cells round the edge are seats. Each player gets one, and their melds
 * go in the same cell, on the side nearer the middle — so the melds are always
 * next to whoever laid them.
 *
 * An earlier version placed everything by angle and then tried to nudge apart
 * whatever collided. It worked until a nudge off the deck pushed a group onto
 * a player, and the fix for that pushed it back. Cells cannot collide, so
 * there is nothing to solve.
 */
const RING = ['b', 'bl', 'l', 'tl', 't', 'tr', 'r', 'br'];

function cellsFor(total) {
  const taken = new Map();
  for (let seat = 0; seat < total; seat += 1) {
    let slot = Math.round(seat * RING.length / total) % RING.length;
    while (taken.has(RING[slot])) slot = (slot + 1) % RING.length;   // a full table
    taken.set(RING[slot], seat);
  }
  const bySeat = new Map();
  for (const [cell, seat] of taken) bySeat.set(seat, cell);
  return bySeat;
}

function fanOfBacks(count) {
  const fan = document.createElement('div');
  fan.className = 'fan';
  const shown = Math.min(count, 14);
  const spread = Math.min(58, shown * 7);
  const step = shown > 1 ? spread / (shown - 1) : 0;
  for (let i = 0; i < shown; i += 1) {
    const back = document.createElement('div');
    back.className = 'card-back back';
    back.style.transform = `rotate(${(-spread / 2 + i * step).toFixed(2)}deg)`;
    fan.append(back);
  }
  return fan;
}

function playerPlate(player, isTurn) {
  const plate = document.createElement('div');
  plate.className = 'player' + (isTurn ? ' is-turn' : '');
  plate.append(fanOfBacks(player.cards));
  const name = document.createElement('div');
  name.className = 'spot-name';
  name.innerHTML = `<span>${escapeText(player.name)}</span>` +
    `<span class="cards">${player.cards}</span>` +
    (player.is_down ? '<span class="down">down</span>' : '');
  plate.append(name);
  return plate;
}

function renderTable() {
  const view = state.view;
  const total = view.players.length;
  const cells = cellsFor(total);

  const melds = new Map();
  for (const placed of view.table) {
    if (!melds.has(placed.owner)) melds.set(placed.owner, []);
    melds.get(placed.owner).push(placed);
  }

  const crowded = total >= 5;
  $('seats').replaceChildren(...view.players.map((player) => {
    const cell = document.createElement('div');
    cell.className = `cell at-${cells.get(player.seat)}` + (crowded ? ' is-crowded' : '');
    cell.style.gridArea = cells.get(player.seat);

    // Your own cards are in your hand below the table, not on it.
    if (!player.is_you) {
      cell.append(playerPlate(player, player.seat === view.current && !view.is_over));
    }
    const mine = melds.get(player.seat);
    if (mine) {
      const tableau = document.createElement('div');
      tableau.className = 'tableau';
      tableau.append(...mine.map(meldElement));
      cell.append(tableau);
    }
    return cell;
  }));
}

function renderPiles() {
  const view = state.view;
  $('deck-count').textContent = view.draw_pile_size;
  const slot = $('discard');
  slot.replaceChildren();
  if (!view.discard_top) return;
  const card = cardElement(view.discard_top);
  const takeable = view.your_turn && view.phase === 'draw';
  if (takeable && !view.you.is_down) {
    // Before going down you may only take this card as part of going down,
    // so it behaves like a card you can pick up and put in the tray.
    card.style.cursor = 'pointer';
    if (state.picked.has(view.discard_top.id)) card.classList.add('picked');
    card.addEventListener('click', () => togglePick(view.discard_top));
    card.title = 'Pick this up as part of going down';
  }
  slot.append(card);
}

function meldElement(placed) {
  const box = document.createElement('div');
  box.className = 'meld';

  const cards = document.createElement('div');
  cards.className = 'meld-cards';
  // A run of eleven is far wider than a run of three, and the table does not
  // get any bigger, so long melds are stacked more tightly. The rank and the
  // suit still have to show in the strip that is left, which is what sets the
  // limit here.
  cards.style.setProperty('--overlap', placed.slots.length > 6 ? '0.64' : '0.42');
  placed.slots.forEach((slot, slotIndex) => {
    const card = cardElement(
      { id: slot.card_id, rank: slot.rank, suit: slot.suit, is_joker: slot.is_joker },
      { standsFor: slot.is_joker ? { rank: slot.rank, suit: slot.suit } : null }
    );
    if (slot.is_joker && canSwapHere(slot)) {
      card.style.cursor = 'pointer';
      card.title = `Swap your ${slot.rank}${PIPS[slot.suit]} in and take the joker`;
      card.addEventListener('click', (event) => {
        event.stopPropagation();
        swapJoker(placed.index, slotIndex, slot);
      });
    }
    cards.append(card);
  });

  const foot = document.createElement('div');
  foot.className = 'meld-foot';
  foot.textContent = placed.value;

  box.append(cards, foot);

  if (canAddTo(placed)) {
    box.classList.add('can-take');
    box.title = placed.kind === 'run'
      ? 'Add the cards you have picked to this run'
      : 'Add the missing suit to this set';
    box.addEventListener('click', () => extendMeld(placed.index));
  }
  return box;
}

/* Your hand is yours to arrange.
 *
 * The server sends the cards in whatever order it likes. `state.handOrder` is
 * the order *you* put them in; anything new is added at the end, anything you
 * no longer hold drops out. Nothing about the order is sent to the server,
 * because the order a hand is held in is not part of the game.
 */
function orderedHand() {
  const byId = new Map(state.view.you.hand.map((card) => [card.id, card]));
  const ordered = [];
  for (const id of state.handOrder) {
    if (byId.has(id)) {
      ordered.push(byId.get(id));
      byId.delete(id);
    }
  }
  ordered.push(...byId.values());          // cards you have just picked up
  state.handOrder = ordered.map((card) => card.id);
  return ordered;
}

function sortedBySuit(cards) {
  const order = { S: 0, H: 1, D: 2, C: 3 };
  return [...cards].sort((a, b) => {
    if (a.is_joker !== b.is_joker) return a.is_joker ? 1 : -1;
    if (a.suit !== b.suit) return order[a.suit] - order[b.suit];
    return RANKS.indexOf(a.rank) - RANKS.indexOf(b.rank);
  });
}

/* Lay the hand out as a fan.
 *
 * Each card is turned a little, and the ones towards the ends sit lower, so
 * the row curves the way a hand of cards does when you hold it. The numbers
 * are kept small on purpose: a steep fan looks good in a screenshot and is
 * miserable to read a rank off.
 *
 * The values go out as CSS custom properties rather than as a transform, so
 * the stylesheet can add to them — the hover lift and the picked-up lift both
 * build on --lift instead of overwriting it.
 */
function fanTheHand(cards) {
  const count = cards.length;
  if (count === 0) return;
  const step = Math.min(2.4, 17 / Math.max(count, 1));   // degrees between cards
  const depth = Math.min(11, count * 0.9);               // how far the ends drop
  cards.forEach((element, index) => {
    const across = count === 1 ? 0 : (index - (count - 1) / 2) / ((count - 1) / 2);
    element.style.setProperty('--tilt', `${(across * step * (count - 1) / 2).toFixed(2)}deg`);
    element.style.setProperty('--lift', `${(across * across * depth).toFixed(1)}px`);
  });
}

function renderHand() {
  const view = state.view;
  $('hand-count').textContent = `(${view.you.hand.length})`;
  $('down-badge').hidden = !view.you.is_down;
  const hand = $('hand');
  const staged = new Set(state.staged.flat().map((spec) => spec.card_id));
  const laid = orderedHand()
    .filter((card) => !staged.has(card.id))
    .map((card) => {
      const element = cardElement(card, { standsFor: state.jokerRoles.get(card.id) });
      if (state.picked.has(card.id)) element.classList.add('picked');
      element.tabIndex = 0;
      element.addEventListener('pointerdown', (event) => beginDrag(event, element, card));
      element.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          togglePick(card);
        }
      });
      return element;
    });
  hand.replaceChildren(...laid);
  fanTheHand(laid);
}

/* Dealing: each card flies out of the deck into its place in the fan, one
 * after another. The deck's position has to be measured, because it moves
 * with the size of the window, so this cannot be a CSS keyframe. */
function flyFromTheDeck() {
  const deck = $('deck').getBoundingClientRect();
  [...$('hand').children].forEach((card, index) => {
    const seat = card.getBoundingClientRect();
    const dx = deck.left - seat.left;
    const dy = deck.top - seat.top;
    card.animate(
      [
        { transform: `translate(${dx}px, ${dy}px) rotate(-14deg) scale(.9)`, opacity: 0 },
        { transform: childTransform(card), opacity: 1 }
      ],
      {
        duration: 420,
        delay: index * DEAL_STAGGER_MS,
        easing: SETTLE,
        fill: 'backwards'
      }
    );
  });
}

/* Picking a card up.
 *
 * The card leaves the row and follows your finger. The cards it left behind
 * close the space immediately, and a space opens wherever you are hovering,
 * so the row answers the card instead of holding a hole open for it. Let go
 * away from your hand and the card goes back where it came from.
 *
 * Every one of those shuffles is animated by `slideCards` below. Without the
 * animation the same code reads as cards teleporting, which is what made the
 * first two attempts at this feel wrong.
 *
 * Two things that are not obvious from the code:
 *
 * 1. The listeners go on the window, not on the card. Moving a node in the
 *    DOM detaches it for an instant, and the browser drops pointer capture
 *    when that happens, so a card listening to its own pointermove stops
 *    hearing anything the moment it first moves.
 * 2. Nothing re-draws while you are dragging. A computer finishing its turn
 *    mid-drag would otherwise rebuild the row and take the card out of your
 *    hand.
 */
const DRAG_THRESHOLD = 5;
const NEAR_THE_HAND = 90;      // how far above or below the row still counts as "in it"
const LIFT_PX = 40;            // how far above your finger the card rides
const SHUFFLE_MS = 190;
const SETTLE = 'cubic-bezier(.22, 1, .36, 1)';   // quick away, slow into place
const DEAL_STAGGER_MS = 70;
const TILT_PER_SPEED = 0.5;     // how much the card leans into the direction it is moving
const MAX_TILT = 16;            // degrees, either way
const TILT_EASE = 0.22;         // how fast the lean catches up with the pointer

/* A card in the fan already carries a turn and a drop of its own. Any
 * animation has to keep them, or the card snaps flat for the length of the
 * animation and then jumps back. */
function childTransform(child) {
  const lift = child.style.getPropertyValue('--lift') || '0px';
  const tilt = child.style.getPropertyValue('--tilt') || '0deg';
  return `translateY(${lift}) rotate(${tilt})`;
}

/* Move things about, then let everything that shifted slide from where it was
 * to where it now is. Measure, change, measure, animate the difference: the
 * browser does the layout and we only play back the change. */
function slideCards(hand, change) {
  const was = new Map([...hand.children].map((child) => [child, child.getBoundingClientRect()]));
  change();
  for (const child of hand.children) {
    const before = was.get(child);
    if (!before) continue;
    const now = child.getBoundingClientRect();
    const dx = before.left - now.left;
    const dy = before.top - now.top;
    if (Math.abs(dx) < 1 && Math.abs(dy) < 1) continue;
    child.animate(
      [
        { transform: `translate(${dx}px, ${dy}px) ${childTransform(child)}` },
        { transform: childTransform(child) }
      ],
      { duration: SHUFFLE_MS, easing: SETTLE }
    );
  }
}

function beginDrag(event, element, card) {
  if (event.button !== undefined && event.button !== 0) return;
  event.preventDefault();
  const hand = $('hand');
  const startX = event.clientX;
  const startY = event.clientY;
  const cameAfter = element.previousElementSibling;   // so it can be put back
  let moved = false;
  let gap = null;
  let size = null;
  let grabX = 0;
  let grabY = 0;
  let rowLeft = 0;
  let rowTop = 0;

  // The card rides above the finger rather than under it, so your hand is not
  // covering the thing you are trying to place, and so a card held over the
  // row is plainly above the row rather than lost among it.
  //
  // It also leans into whichever way it is being moved, and straightens up
  // again when it stops, the way a light piece of card would against the air.
  // The lean chases the pointer rather than matching it exactly, which is
  // what keeps it from twitching on every small movement.
  let at = { x: startX, y: startY };
  let lean = { x: 0, y: 0 };
  let want = { x: 0, y: 0 };
  let frame = 0;

  const cap = (value) => Math.max(-MAX_TILT, Math.min(MAX_TILT, value));

  // The card is moved with left and top, and only turned with a transform.
  //
  // It was briefly moved with translate3d instead, which reads better on
  // paper: the browser can shift a thing about without working out the page
  // layout again. In Chrome it then stopped being drawn at all. Everything
  // else carried on working — the row closed up, the space opened in the
  // right place — so the card was in the right place and simply never
  // painted. Moving a thing with a 3D transform hands it to the part of the
  // browser that draws layers separately, and that is a part worth staying
  // out of for a card game.
  //
  // The row's position is measured once, when the card is picked up, rather
  // than on every frame. Reading it back out of the page sixty times a second
  // was the real cost, not the left and top.
  const paint = () => {
    element.style.left = `${(at.x - rowLeft - grabX).toFixed(1)}px`;
    element.style.top = `${(at.y - rowTop - grabY - LIFT_PX).toFixed(1)}px`;
    element.style.transform =
      `perspective(1200px) rotateY(${lean.x.toFixed(2)}deg)`
      + ` rotateX(${lean.y.toFixed(2)}deg)`
      + ` rotate(${(lean.x * -0.25 - 4).toFixed(2)}deg) scale(1.12)`;
  };

  const tick = () => {
    lean.x += (want.x - lean.x) * TILT_EASE;
    lean.y += (want.y - lean.y) * TILT_EASE;
    want.x *= 0.82;                      // with no new movement the lean falls away
    want.y *= 0.82;
    paint();
    frame = requestAnimationFrame(tick);
  };

  const follow = (x, y) => {
    want.x = cap((x - at.x) * TILT_PER_SPEED);
    want.y = cap((at.y - y) * TILT_PER_SPEED);
    at = { x, y };
    paint();
  };

  const lift = () => {
    // Where you took hold of the card is measured against offsetLeft and
    // offsetTop — the card's place in the row, ignoring the turn the fan has
    // given it. Measuring against its bounding rect instead, as this once
    // did, uses the box drawn *round* the turned card, which starts further
    // left than the card does; the card then sat off to one side by an amount
    // that changed with how far along the fan it was.
    const row = hand.getBoundingClientRect();
    rowLeft = row.left;
    rowTop = row.top;
    grabX = startX - (rowLeft + element.offsetLeft);
    grabY = startY - (rowTop + element.offsetTop);
    size = { width: element.offsetWidth, height: element.offsetHeight };
    element.style.width = `${size.width}px`;
    element.style.height = `${size.height}px`;
    // Taking the card out of the row is part of what dragging *is*, so the
    // code that does the dragging sets it, rather than leaving it to a
    // stylesheet rule that has to arrive and has to win.
    //
    // This is not belt and braces. A browser running one old stylesheet showed
    // exactly what happens without it: a card positioned `relative` keeps its
    // place in the row while being drawn somewhere else, so the hand has a
    // hole in it and the card is nowhere near the pointer.
    element.style.position = 'absolute';
    element.style.zIndex = '999';
    // The card stays where it is in the DOM and is taken out of the flow
    // instead, so the row closes up behind it. It is never handed to another
    // element, which is the part that used to go wrong.
    slideCards(hand, () => element.classList.add('dragging'));
    follow(startX, startY);
    hand.classList.add('holding');
    state.dragging = true;
    frame = requestAnimationFrame(tick);
  };

  const nearTheHand = (y) => {
    const row = hand.getBoundingClientRect();
    return y > row.top - NEAR_THE_HAND && y < row.bottom + NEAR_THE_HAND;
  };

  const openSpace = (x, y) => {
    if (!gap) {
      gap = document.createElement('div');
      gap.className = 'card-gap';
      gap.style.width = `${size.width}px`;
      gap.style.height = `${size.height}px`;
    }
    const before = cardAfterPointer(hand, gap, x, y);
    if (gap.parentElement === hand && before === gap.nextSibling) return;
    slideCards(hand, () => {
      if (before) hand.insertBefore(gap, before);
      else hand.append(gap);
    });
  };

  const closeSpace = () => {
    if (!gap || gap.parentElement !== hand) return;
    slideCards(hand, () => gap.remove());
  };

  const onMove = (move) => {
    if (!moved && Math.hypot(move.clientX - startX, move.clientY - startY) < DRAG_THRESHOLD) return;
    if (!moved) {
      moved = true;
      lift();
    }
    follow(move.clientX, move.clientY);
    if (nearTheHand(move.clientY)) openSpace(move.clientX, move.clientY);
    else closeSpace();
  };

  const stop = () => {
    window.removeEventListener('pointermove', onMove);
    window.removeEventListener('pointerup', stop);
    window.removeEventListener('pointercancel', stop);
    if (!moved) {
      togglePick(card);
      return;
    }
    // Where it lands: the space being held open, or else back where it was.
    // A card dropped over the table is not lost, it simply goes home.
    slideCards(hand, () => {
      if (gap && gap.parentElement === hand) hand.insertBefore(element, gap);
      else if (cameAfter && cameAfter.parentElement === hand) cameAfter.after(element);
      else hand.prepend(element);
      if (gap) gap.remove();
      element.classList.remove('dragging');
      element.style.position = '';
      element.style.zIndex = '';
      element.style.transform = '';
      element.style.left = '';
      element.style.top = '';
      element.style.width = '';
      element.style.height = '';
    });
    cancelAnimationFrame(frame);
    hand.classList.remove('holding');
    state.dragging = false;
    rememberHandOrder();
    render();   // rebuild from the hand the server sent, so nothing can go missing
    settle($('hand').querySelector(`[data-id="${card.id}"]`));
  };

  window.addEventListener('pointermove', onMove);
  window.addEventListener('pointerup', stop);
  window.addEventListener('pointercancel', stop);
}

/* A card that has just landed gives a small bounce and turns the last few
 * degrees into line, instead of stopping dead. */
function settle(element) {
  if (!element) return;
  const home = childTransform(element);
  element.animate(
    [
      { transform: `${home} rotate(-4deg) scale(1.09)`, offset: 0 },
      { transform: `${home} rotate(1deg) scale(.985)`, offset: 0.55 },
      { transform: home, offset: 1 }
    ],
    { duration: 320, easing: SETTLE }
  );
}

/* Which card should the space open in front of? The hand wraps onto more than
 * one row, so a card on a lower row always comes later, and within a row it is
 * decided by the middle of each card. */
function cardAfterPointer(hand, gap, x, y) {
  for (const child of hand.children) {
    if (child === gap || child.classList.contains('dragging')) continue;
    const box = child.getBoundingClientRect();
    if (y < box.bottom && (y < box.top || x < box.left + box.width / 2)) return child;
  }
  return null;
}

function rememberHandOrder() {
  const staged = state.staged.flat().map((spec) => spec.card_id);
  const shown = [...$('hand').children]
    .filter((child) => child.dataset.id !== undefined)
    .map((child) => Number(child.dataset.id));
  state.handOrder = [...shown, ...staged.filter((id) => !shown.includes(id))];
}

function renderTray() {
  const tray = $('tray');
  tray.hidden = state.staged.length === 0;
  if (tray.hidden) return;
  $('tray-melds').replaceChildren(...state.staged.map((spec, index) => {
    const box = document.createElement('div');
    box.className = 'tray-meld';
    box.title = 'Put these cards back in your hand';
    spec.forEach((entry) => {
      const card = findCard(entry.card_id);
      box.append(cardElement(card, { standsFor: entry.rank ? { rank: entry.rank, suit: entry.suit } : null }));
    });
    box.addEventListener('click', () => {
      state.staged.splice(index, 1);
      scoreStaged();
    });
    return box;
  }));
  const info = state.stagedInfo;
  const label = tray.querySelector('.tray-label');
  label.textContent = info && info.already_down ? 'To lay down' : 'Going down';
  if (!info) {
    $('tray-total').textContent = '…';
  } else if (!info.ok) {
    $('tray-total').textContent = info.problem;
  } else if (info.already_down) {
    $('tray-total').textContent = `${info.total} points`;
  } else if (info.enough_to_go_down) {
    $('tray-total').textContent = `${info.total} — enough to go down`;
  } else {
    $('tray-total').textContent = `${info.total} of the 41 you need`;
  }
}

function renderLog() {
  $('log').replaceChildren(...state.log.map((line) => {
    const item = document.createElement('li');
    if (line.startsWith('---')) {
      item.className = 'turn';
      item.textContent = line.replace(/^-+\s*|\s*-+$/g, '');
    } else {
      if (state.view && line.startsWith(state.view.you.name + ' ')) item.className = 'mine';
      item.textContent = line;
    }
    return item;
  }));
}

/* ───────────────── what you can do right now ───────────────── */

function pickedCards() {
  return [...state.picked].map(findCard).filter(Boolean);
}

function pickedInHand() {
  const staged = new Set(state.staged.flat().map((spec) => spec.card_id));
  return pickedCards().filter((card) => !staged.has(card.id) && card.id !== discardTopId());
}

/* The cards a meld could be built from right now.
 *
 * That is your hand plus, if you have picked it up, the card on top of the
 * discard pile. Leaving the discard out of this count was why a meld of two
 * hand cards and the card you wanted to take could never be set aside: the
 * button that sets it aside wants three cards and only ever saw two. Without
 * that, there was no way to take the pile card at all.
 */
function pickedForMeld() {
  const fromHand = pickedInHand();
  return state.picked.has(discardTopId()) ? fromHand.concat(state.view.discard_top) : fromHand;
}

function discardTopId() {
  return state.view.discard_top ? state.view.discard_top.id : null;
}

function canAddTo(placed) {
  const view = state.view;
  if (!view.your_turn || view.phase !== 'action' || !view.you.is_down) return false;
  if (pickedInHand().length === 0) return false;
  // A run grows at either end. A three of a kind grows to four. A four of a
  // kind has nowhere left to go.
  return placed.kind === 'run' || placed.slots.length < 4;
}

function canSwapHere(slot) {
  const view = state.view;
  if (!view.your_turn || view.phase !== 'action' || !view.you.is_down) return false;
  return view.you.hand.some((card) => card.rank === slot.rank && card.suit === slot.suit);
}

function button(label, { onClick, secondary = false, disabled = false, title = '' }) {
  const element = document.createElement('button');
  element.className = 'act' + (secondary ? ' secondary' : '');
  element.textContent = label;
  element.disabled = disabled;
  if (title) element.title = title;
  element.addEventListener('click', onClick);
  return element;
}

function renderControls() {
  const view = state.view;
  const holder = $('controls');
  holder.replaceChildren();
  if (view.is_over || view.stuck) return;
  if (!view.your_turn) return;

  const picked = pickedInHand();
  const one = picked.length === 1 ? picked[0] : null;
  const discard = view.discard_top;
  const info = state.stagedInfo;

  if (view.phase === 'draw') {
    holder.append(button('Draw from deck', { onClick: () => play({ action: 'draw' }) }));
    if (discard && view.you.is_down) {
      holder.append(button(`Take ${label(discard)}`, {
        secondary: true,
        onClick: () => play({ action: 'take_discard', melds: [] })
      }));
    }
    if (discard && !view.you.is_down) {
      // The card you take does not have to be part of what you go down with;
      // it is yours either way. All that matters is that the melds reach 41.
      const ready = state.staged.length > 0 && info && info.ok && info.enough_to_go_down;
      holder.append(button(
        `Take ${label(discard)} and go down${info && info.ok ? ` (${info.total})` : ''}`,
        {
          secondary: true,
          disabled: !ready,
          title: ready ? '' : 'Set aside melds worth 41 or more first',
          onClick: () => play({ action: 'take_discard', melds: state.staged })
        }
      ));
    }
  }

  if (view.phase === 'action' || view.phase === 'draw') {
    if (pickedForMeld().length >= 3) {
      holder.append(button('Hold as a meld', {
        secondary: true,
        onClick: holdAsMeld,
        title: 'Set these aside as one meld'
      }));
    }
    if (state.staged.length > 0 && view.phase === 'action') {
      const enough = info && info.ok && (info.already_down || info.enough_to_go_down);
      holder.append(button(view.you.is_down ? 'Lay it down' : `Go down${info && info.ok ? ` (${info.total})` : ''}`, {
        disabled: !enough,
        title: enough ? '' : 'You need 41 points the first time you go down',
        onClick: () => play({ action: 'lay_melds', melds: state.staged })
      }));
    }
  }

  if (view.phase === 'action' || view.phase === 'discard_only') {
    // A joker can go only as your last card, and doing so wins the game.
    const lastCard = view.you.hand.length === 1;
    const jokerStuck = one && one.is_joker && !lastCard;
    holder.append(button(
      one ? (lastCard ? `Discard ${label(one)} and win` : `Discard ${label(one)}`) : 'Discard',
      {
        disabled: !one || jokerStuck,
        title: jokerStuck
          ? 'A joker can only be discarded as your last card'
          : 'Pick one card, then discard it',
        onClick: () => play({ action: 'discard', card_id: one.id })
      }
    ));
  }

  if (state.picked.size > 0 || state.staged.length > 0) {
    holder.append(button('Start over', {
      secondary: true,
      onClick: () => { state.picked.clear(); state.jokerRoles.clear(); state.staged = []; state.stagedInfo = null; render(); }
    }));
  }
}

function renderTurnNote() {
  const view = state.view;
  const note = $('turn-note');
  note.classList.toggle('is-you', Boolean(view.your_turn));
  if (view.is_over) {
    note.textContent = view.winner === view.seat ? 'You won.' : `${view.winner_name} won.`;
  } else if (view.your_turn) {
    note.textContent = view.phase === 'draw'
      ? 'Your turn — take a card.'
      : 'Your turn — play what you like, then discard.';
  } else if (view.stuck) {
    note.textContent = 'Nobody can move. The game ends with no winner.';
  } else {
    note.textContent = `${view.players[view.current].name} is thinking…`;
  }
}

function renderSelection() {
  const count = pickedInHand().length + (state.picked.has(discardTopId()) ? 1 : 0);
  $('selection').textContent = count ? `${count} picked` : '';
}

function render() {
  if (!state.view) return;
  if (state.dragging) return;    // never rebuild the row out from under a held card
  renderTurnNote();
  renderTable();
  renderPiles();
  renderTray();
  renderHand();
  renderSelection();
  renderControls();
  renderLog();
  if (state.view.is_over || state.view.stuck) showResult();
}

/* ───────────────── moves ───────────────── */

function togglePick(card) {
  if (state.picked.has(card.id)) {
    state.picked.delete(card.id);
    state.jokerRoles.delete(card.id);
    render();
    return;
  }
  state.picked.add(card.id);
  render();
}

async function holdAsMeld() {
  const cards = pickedForMeld();
  const jokers = cards.filter((card) => card.is_joker && !state.jokerRoles.has(card.id));
  for (const joker of jokers) {
    const role = await askAboutJoker(joker, cards);
    if (!role) return;
    state.jokerRoles.set(joker.id, role);
  }
  state.staged.push(cards.map((card) => {
    const role = state.jokerRoles.get(card.id);
    return role ? { card_id: card.id, rank: role.rank, suit: role.suit } : { card_id: card.id };
  }));
  state.picked.clear();
  await scoreStaged();
}

async function scoreStaged() {
  if (state.staged.length === 0) {
    state.stagedInfo = null;
    render();
    return;
  }
  render();
  try {
    state.stagedInfo = await send(`/api/games/${state.gameId}/check`, { melds: state.staged });
  } catch (problem) {
    state.stagedInfo = { ok: false, problem: problem.message, total: 0 };
  }
  render();
}

async function play(move) {
  say('');
  try {
    absorb(await send(`/api/games/${state.gameId}/move`, move));
  } catch (problem) {
    say(problem.message, true);
  }
}

async function extendMeld(meldIndex) {
  const cards = pickedInHand();
  const jokers = cards.filter((card) => card.is_joker && !state.jokerRoles.has(card.id));
  for (const joker of jokers) {
    const role = await askAboutJoker(joker, cards);
    if (!role) return;
    state.jokerRoles.set(joker.id, role);
  }
  await play({
    action: 'extend',
    meld_index: meldIndex,
    cards: cards.map((card) => {
      const role = state.jokerRoles.get(card.id);
      return role ? { card_id: card.id, rank: role.rank, suit: role.suit } : { card_id: card.id };
    })
  });
}

async function swapJoker(meldIndex, slotIndex, slot) {
  const card = state.view.you.hand.find((c) => c.rank === slot.rank && c.suit === slot.suit);
  if (!card) return;
  await play({ action: 'swap_joker', meld_index: meldIndex, slot_index: slotIndex, card_id: card.id });
}

/* ───────────────── the joker question ───────────────── */

function guessJokerRole(others) {
  const real = others.filter((card) => !card.is_joker);
  if (real.length === 0) return { rank: 'A', suit: 'S' };
  const ranks = new Set(real.map((card) => card.rank));
  const suits = new Set(real.map((card) => card.suit));
  if (ranks.size === 1) {
    const missing = ['S', 'H', 'D', 'C'].find((suit) => !suits.has(suit));
    return { rank: real[0].rank, suit: missing || real[0].suit };
  }
  if (suits.size === 1) {
    const numbers = real.map((card) => RANKS.indexOf(card.rank) + 1).sort((a, b) => a - b);
    for (let n = numbers[0]; n < numbers[numbers.length - 1]; n += 1) {
      if (!numbers.includes(n)) return { rank: RANKS[n - 1], suit: real[0].suit };
    }
    const next = numbers[numbers.length - 1] + 1;
    if (next <= 13) return { rank: RANKS[next - 1], suit: real[0].suit };
    return { rank: 'A', suit: real[0].suit };
  }
  return { rank: real[0].rank, suit: real[0].suit };
}

function askAboutJoker(joker, others) {
  return new Promise((resolve) => {
    const dialog = $('joker');
    const rankSelect = $('joker-rank');
    const suitSelect = $('joker-suit');
    rankSelect.replaceChildren(...RANKS.map((rank) => new Option(rank, rank)));
    const guess = guessJokerRole(others.filter((card) => card.id !== joker.id));
    rankSelect.value = guess.rank;
    suitSelect.value = guess.suit;
    $('joker-which').textContent = 'Jokers are worth nothing, but they hold a place in the meld.';
    dialog.returnValue = '';
    const done = () => {
      dialog.removeEventListener('close', done);
      resolve(dialog.returnValue === 'ok' ? { rank: rankSelect.value, suit: suitSelect.value } : null);
    };
    dialog.addEventListener('close', done);
    dialog.showModal();
  });
}

/* ───────────────── odds and ends ───────────────── */

function findCard(id) {
  if (!state.view) return null;
  return state.view.you.hand.find((card) => card.id === id)
    || (state.view.discard_top && state.view.discard_top.id === id ? state.view.discard_top : null);
}

function label(card) {
  return card.is_joker ? 'the joker' : `${card.rank}${PIPS[card.suit]}`;
}

function escapeText(text) {
  const holder = document.createElement('span');
  holder.textContent = text;
  return holder.innerHTML;
}

function say(text, bad = false) {
  const message = $('message');
  message.textContent = text;
  message.classList.toggle('bad', bad);
}

function showResult() {
  const view = state.view;
  const dialog = $('result');
  if (dialog.open) return;
  if (view.stuck) $('result-line').textContent = 'Nobody can move. The game ends with no winner.';
  else if (view.winner === view.seat) $('result-line').textContent = 'You win. Every card gone.';
  else $('result-line').textContent = `${view.winner_name} wins.`;
  dialog.showModal();
}

/* ───────────────── starting and stopping ───────────────── */

async function deal() {
  $('deal').disabled = true;
  state.turnLoop += 1;        // any timer from the last game stops here
  try {
    const data = await send('/api/games', { players: state.players, name: 'You' });
    state.gameId = data.game_id;
    $('start').hidden = true;
    $('table').hidden = false;
    state.handOrder = sortedBySuit(data.view.you.hand).map((card) => card.id);
    absorb(data);
    flyFromTheDeck();
  } catch (problem) {
    say(problem.message, true);
  } finally {
    $('deal').disabled = false;
  }
}

function wireUp() {
  document.querySelectorAll('.seat').forEach((seat) => {
    seat.addEventListener('click', () => {
      document.querySelectorAll('.seat').forEach((other) => {
        other.classList.remove('is-chosen');
        other.setAttribute('aria-checked', 'false');
      });
      seat.classList.add('is-chosen');
      seat.setAttribute('aria-checked', 'true');
      state.players = Number(seat.dataset.players);
    });
  });
  $('deal').addEventListener('click', deal);
  $('sort').addEventListener('click', () => {
    if (!state.view) return;
    state.handOrder = sortedBySuit(state.view.you.hand).map((card) => card.id);
    render();
  });

  // Seats are placed in pixels worked out from the size of the felt, so they
  // have to be worked out again when that size changes.
  let resizing;
  window.addEventListener('resize', () => {
    clearTimeout(resizing);
    resizing = setTimeout(() => { if (state.view) render(); }, 120);
  });
  $('again').addEventListener('click', () => { $('result').close(); deal(); });
  $('quit').addEventListener('click', () => {
    if ($('result').open) $('result').close();
    state.turnLoop += 1;
    state.gameId = null;
    state.view = null;
    state.handOrder = [];
    $('table').hidden = true;
    $('start').hidden = false;
  });
}

wireUp();
