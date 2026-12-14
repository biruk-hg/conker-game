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
const PIPS = { S: '♠', H: '♥', D: '♦', C: '♣' };
const SUIT_NAMES = { S: 'spades', H: 'hearts', D: 'diamonds', C: 'clubs' };
const RED = ['H', 'D'];

const state = {
  gameId: null,
  view: null,
  log: [],
  players: 3,
  picked: new Set(),     // card ids you have lifted out of your hand
  jokerRoles: new Map(), // card id -> { rank, suit }, what a picked joker stands for
  staged: [],            // melds you are holding, ready to go down with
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
  state.view = data.view;
  state.log = data.log || [];
  state.picked.clear();
  state.jokerRoles.clear();
  state.staged = [];
  state.stagedInfo = null;
  render();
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

function renderOpponents() {
  const view = state.view;
  $('opponents').replaceChildren(...view.players.map((player) => {
    const chip = document.createElement('div');
    chip.className = 'opponent' + (player.seat === view.current && !view.is_over ? ' is-turn' : '');
    chip.innerHTML = `<span>${player.is_you ? 'You' : escapeText(player.name)}</span>` +
      `<span class="cards">${player.cards}</span>` +
      (player.is_down ? '<span class="down">down</span>' : '');
    return chip;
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

function renderMelds() {
  const view = state.view;
  const holder = $('melds');
  $('melds-empty').hidden = view.table.length > 0;
  holder.replaceChildren(...view.table.map((placed) => {
    const box = document.createElement('div');
    box.className = 'meld';

    const cards = document.createElement('div');
    cards.className = 'meld-cards';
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
    foot.innerHTML = `<span>${escapeText(placed.owner_name)}</span>` +
      `<span class="worth">${placed.value}</span>`;

    box.append(cards, foot);

    if (canAddTo(placed)) {
      box.classList.add('can-take');
      box.title = 'Add the cards you have picked to this run';
      box.addEventListener('click', () => extendMeld(placed.index));
    }
    return box;
  }));
}

function renderHand() {
  const view = state.view;
  $('hand-count').textContent = view.you.cards_label || `(${view.you.hand.length})`;
  $('down-badge').hidden = !view.you.is_down;
  const hand = $('hand');
  const staged = new Set(state.staged.flat().map((spec) => spec.card_id));
  hand.replaceChildren(...sortHand(view.you.hand)
    .filter((card) => !staged.has(card.id))
    .map((card, index) => {
      const element = cardElement(card, { standsFor: state.jokerRoles.get(card.id) });
      if (state.picked.has(card.id)) element.classList.add('picked');
      element.style.animationDelay = `${index * 32}ms`;
      element.tabIndex = 0;
      element.addEventListener('click', () => togglePick(card));
      element.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          togglePick(card);
        }
      });
      return element;
    }));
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
  if (!info) {
    $('tray-total').textContent = '…';
  } else if (!info.ok) {
    $('tray-total').textContent = info.problem;
  } else if (info.already_down) {
    $('tray-total').textContent = `${info.total} points`;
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

function discardTopId() {
  return state.view.discard_top ? state.view.discard_top.id : null;
}

function canAddTo(placed) {
  const view = state.view;
  if (!view.your_turn || view.phase !== 'action' || !view.you.is_down) return false;
  return placed.kind === 'run' && pickedInHand().length > 0;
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
  if (view.is_over) return;
  if (!view.your_turn) {
    holder.append(Object.assign(document.createElement('span'), {
      className: 'message',
      textContent: 'The computer is playing.'
    }));
    return;
  }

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
      const ready = state.staged.length > 0 && info && info.ok && info.enough_to_go_down;
      const taken = state.staged.flat().some((spec) => spec.card_id === discard.id);
      holder.append(button(`Take ${label(discard)} and go down`, {
        secondary: true,
        disabled: !ready || !taken,
        title: taken
          ? 'Hold enough melds to reach 41 first'
          : `Pick up ${label(discard)} and put it in a meld first`,
        onClick: () => play({ action: 'take_discard', melds: state.staged })
      }));
    }
  }

  if (view.phase === 'action' || view.phase === 'draw') {
    if (picked.length >= 3) {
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
    holder.append(button(one ? `Discard ${label(one)}` : 'Discard', {
      disabled: !one || one.is_joker,
      title: one && one.is_joker ? 'A joker can never be discarded' : 'Pick one card, then discard it',
      onClick: () => play({ action: 'discard', card_id: one.id })
    }));
  }

  if (state.picked.size > 0 || state.staged.length > 0) {
    holder.append(button('Start over', {
      secondary: true,
      onClick: () => { state.picked.clear(); state.jokerRoles.clear(); state.staged = []; state.stagedInfo = null; render(); }
    }));
  }
}

function renderSelection() {
  const count = pickedInHand().length + (state.picked.has(discardTopId()) ? 1 : 0);
  $('selection').textContent = count ? `${count} picked` : '';
}

function render() {
  if (!state.view) return;
  renderOpponents();
  renderPiles();
  renderMelds();
  renderTray();
  renderHand();
  renderSelection();
  renderControls();
  renderLog();
  if (state.view.is_over) showResult();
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
  const cards = pickedInHand().concat(
    state.picked.has(discardTopId()) ? [state.view.discard_top] : []
  );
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

function sortHand(cards) {
  const order = { S: 0, H: 1, D: 2, C: 3 };
  return [...cards].sort((a, b) => {
    if (a.is_joker !== b.is_joker) return a.is_joker ? 1 : -1;
    if (a.suit !== b.suit) return order[a.suit] - order[b.suit];
    return RANKS.indexOf(a.rank) - RANKS.indexOf(b.rank);
  });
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
  $('result-line').textContent = view.winner === view.seat
    ? 'You win. Every card gone.'
    : `${view.winner_name} wins.`;
  dialog.showModal();
}

/* ───────────────── starting and stopping ───────────────── */

async function deal() {
  $('deal').disabled = true;
  try {
    const data = await send('/api/games', { players: state.players, name: 'You' });
    state.gameId = data.game_id;
    $('start').hidden = true;
    $('table').hidden = false;
    absorb(data);
    $('hand').classList.add('dealing');
    setTimeout(() => $('hand').classList.remove('dealing'), 900);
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
  $('again').addEventListener('click', () => { $('result').close(); deal(); });
  $('quit').addEventListener('click', () => {
    if ($('result').open) $('result').close();
    state.gameId = null;
    state.view = null;
    $('table').hidden = true;
    $('start').hidden = false;
  });
}

wireUp();
