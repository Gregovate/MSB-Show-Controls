// Run the actual card's handlers with local HA state. No production service calls.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../ha/www/msb-counter-timers.js'), 'utf8');
const timers = [
  ['car', 0, 'input_number.enter_cardetectms', 950, 925, 'ms'],
  ['gate', 0, 'input_number.exit_cardetectms', 750, 725, 'ms'],
  ['car', 1, 'input_number.enter_stuck_timeout_s', 60, 65, 's'],
  ['gate', 1, 'input_number.gate_stuck_timeout_s', 60, 55, 's'],
];

function element() {
  const children = new Map();
  return {
    querySelector(selector) {
      if (!children.has(selector)) children.set(selector, element());
      return children.get(selector);
    },
    querySelectorAll(selector) {
      assert.equal(selector, '.row');
      return [element(), element()];
    },
    focus() {}, select() {}, setAttribute() {},
  };
}

function fixture(counter = 'car') {
  let Card, now = 1000, expire;
  const document = new EventTarget();
  const calls = [];
  const states = {};
  for (const [, i, id, n] of timers) {
    states[id] = {state: String(n), attributes: i === 0 ?
      {min: 100, max: 3500, step: 25} : {min: 0, max: 400, step: 5}};
  }
  const ha = {user: {is_admin: true, id: 'greg'}, states, connection: new EventTarget(),
    callService: async (...args) => calls.push(structuredClone(args))};
  vm.runInNewContext(source, {
    document, Date: {now: () => now},
    setTimeout(fn, ms) {assert.equal(ms, 60000); expire = fn; return 1;},
    clearTimeout() {expire = undefined;},
    HTMLElement: class { attachShadow() { this.shadowRoot = element(); } },
    customElements: {get() {}, define(name, ctor) {Card = ctor;}},
  });
  const card = new Card();
  card.setConfig({counter});
  card.isConnected = true;
  card.connectedCallback();
  card.hass = ha;
  const click = id => card.find('#' + id).onclick();
  const edit = (i, next) => {
    card.rows[i].querySelector('button').onclick();
    card.find('#draft').value = String(next);
  };
  return {card, ha, calls, document, click, edit, expire: () => expire(), late: () => now += 61000};
}

for (const [role, i, id, value, next, unit] of timers) {
  test(id + ' sends only the reviewed value, once', async () => {
    const {card, ha, calls, click, edit} = fixture(role);
    const output = card.rows[i].querySelector('output');
    assert.equal(card.find('section').hidden, true);
    assert.equal(output.textContent, value + ' ' + unit);
    edit(i, next);
    card.hass = {...ha, unrelatedUpdate: true};
    assert.equal(card.find('#draft').value, String(next));
    click('review');
    assert.equal(card.find('#confirm').hidden, false);
    assert.ok(card.find('#preview').textContent.includes(value + ' ' + unit + ' → ' + next + ' ' + unit));
    assert.equal(ha.states[id].state, String(value));
    assert.equal(calls.length, 0);
    await Promise.all([click('confirm'), click('confirm')]);
    assert.deepEqual(calls, [['input_number', 'set_value', {entity_id: id, value: next}]]);
    assert.equal(card.find('section').hidden, true);
    assert.equal(output.textContent, value + ' ' + unit); // No optimistic display.
    ha.states[id].state = String(next);
    card.hass = ha;
    assert.equal(output.textContent, next + ' ' + unit);
  });
}

test('cancel, escape, expiry, hidden tab, disconnected card or HA session all discard edits', async () => {
  for (const stop of [
    f => f.click('cancel'),
    f => f.card.find('section').onkeydown({key: 'Escape'}),
    f => f.expire(),
    f => f.late(), // Background timer throttling cannot extend the confirmation window.
    f => { f.document.hidden = true; f.document.dispatchEvent(new Event('visibilitychange')); },
    f => f.card.disconnectedCallback(),
    f => f.ha.connection.dispatchEvent(new Event('disconnected')),
    f => f.card.hass = {...f.ha, connected: false},
    f => f.card.hass = {...f.ha, connection: new EventTarget()},
    f => f.ha.user.is_admin = false,
    f => f.card.hass = {...f.ha, user: {id: 'other', is_admin: true}},
    f => f.card.setConfig({counter: 'gate'}),
  ]) {
    const f = fixture();
    f.edit(0, 900);
    f.click('review');
    stop(f);
    await f.click('confirm');
    assert.equal(f.card.find('section').hidden, true);
    assert.equal(f.calls.length, 0);
  }
});

test('stale settings and changed limits cancel confirmation', async () => {
  for (const change of [
    state => state.state = '775',
    state => state.last_changed = '2026-12-14T19:00:00Z',
    state => state.attributes.step = 100,
    state => state.state = 'unavailable',
  ]) {
    const {card, ha, calls, click, edit} = fixture('gate');
    edit(0, 700);
    click('review');
    change(ha.states['input_number.exit_cardetectms']);
    card.hass = ha;
    await click('confirm');
    assert.equal(card.find('section').hidden, true);
    assert.equal(calls.length, 0);
  }
});

test('only admins with a numeric reading and limits can edit', () => {
  const {card, ha, edit} = fixture();
  ha.user.is_admin = false;
  card.hass = ha;
  assert.ok(card.rows.every(row => row.querySelector('button').hidden));
  edit(0, 800);
  assert.equal(card.draft, null);
  ha.user.is_admin = true;
  ha.states['input_number.enter_cardetectms'].state = 'unknown';
  delete ha.states['input_number.enter_stuck_timeout_s'].attributes.step;
  card.hass = ha;
  assert.ok(card.rows.every(row => row.querySelector('button').disabled));
  assert.equal(card.rows[0].querySelector('output').textContent, 'Unavailable');
  assert.throws(() => card.setConfig({counter: 'other'}));
});

test('blank, unchanged, invalid, out-of-step or out-of-range values never write', async () => {
  for (const [i, values] of [[0, ['', 950, 99, 925.5, '1e3', '-125', 930, 3050]], [1, [0, 60, 305, 63]]]) {
    for (const next of values) {
      const {edit, click, calls} = fixture();
      edit(i, next);
      click('review');
      await click('confirm');
      assert.equal(calls.length, 0);
    }
  }
});

test('service failure relocks without retrying', async () => {
  const {card, ha, click, edit} = fixture();
  let count = 0;
  ha.callService = async () => {count++; throw new Error('offline');};
  edit(1, 65);
  click('review');
  await click('confirm');
  assert.equal(count, 1);
  assert.equal(card.find('section').hidden, true);
  assert.match(card.find('#status').textContent, /unconfirmed/);
});
