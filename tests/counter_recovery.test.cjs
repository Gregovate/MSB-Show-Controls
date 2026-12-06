const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, '../ha/www/msb-counter-recovery.js'), 'utf8');
function fixture() {
  let Card;
  const sends = [];
  const clock = {ms: 100000};
  vm.runInNewContext(source, {
    Date: {now: () => clock.ms},
    HTMLElement: class { attachShadow() {} },
    customElements: {get() {}, define(name, constructor) { Card = constructor; }}
  });
  const card = new Card();
  card.connection = {connected: true};
  card.ha = {user: {is_admin: true}, callService: async (...args) => sends.push(args)};
  const status = (id, reason, extra = {}, retain = false) =>
    card.receive(id, 'status', {retain, payload: JSON.stringify({
      device: 'esp' + id, boot: '2026-12-06 08:31:46', mqttState: 'CONNECTED',
      sdAvailable: true, countsReady: true, journalHealth: 'OK', sdRecoveryReason: reason,
      journalArchive: reason ? 'SD_RECOVERY_REQUIRED' : 'IDLE', journalFreeRecords: 2228, ...extra
    })});
  const token = (id, payload, retain = false) => card.receive(id, 'sdRecoveryAcknowledgement', {payload, retain});
  for (const id of ['CarCounter', 'GateCounter']) {
    card.rows[id] = {action: {}, cancel: {}, detail: {}, feedback: {}};
  }
  return {card, status, token, clock, sends};
}

test('only the reviewed counter is acknowledged, and only a live device reply confirms it', async () => {
  const {card, status, token, sends} = fixture();
  const g = 'GateCounter';
  const row = card.rows[g];
  status(g, 'PREBOOT_PASSAGE_UNCONFIRMED', {}, true);
  token(g, '123,1040', true);
  assert.equal(row.action.disabled, true);
  status(g, 'PREBOOT_PASSAGE_UNCONFIRMED');
  assert.equal(row.action.disabled, true);
  status('CarCounter', '');
  token(g, '123,1040');
  assert.equal(row.action.disabled, false);
  assert.equal(card.rows.CarCounter.action.disabled, true);
  await card.acknowledge(g);
  assert.equal(sends.length, 0);
  token(g, '456,1042');
  assert.equal(row.cancel.hidden, true);
  await card.acknowledge(g);
  await card.acknowledge(g);
  assert.equal(sends.length, 1);
  assert.equal(JSON.stringify(sends[0]), JSON.stringify(['mqtt', 'publish', {
    topic: 'msb/traffic/GateCounter/Config/ackStorageRecovery', payload: '456,1042', qos: 0, retain: false
  }]));
  await card.acknowledge(g);
  assert.equal(sends.length, 1);
  assert.match(row.feedback.textContent, /Waiting for confirmation/);
  status(g, '', {}, true);
  assert.doesNotMatch(row.feedback.textContent, /Confirmed by/);
  status(g, '');
  token(g, '');
  assert.match(row.feedback.textContent, /Confirmed by Gate/);
  assert.equal(row.action.disabled, true);
});

test('offline, stale, rebooted, retracted and malformed values cannot authorize recovery', async () => {
  const {card, status, token, sends, clock} = fixture();
  const c = 'CarCounter';
  const row = card.rows[c];
  const reason = 'PASSAGE_LOG_LENGTH_CHANGED';
  status(c, reason);
  for (const value of ['', '0,0', '11,', 'unknown', ' 12,34', '12,34\n']) {
    token(c, value);
    assert.equal(row.action.disabled, true, JSON.stringify(value));
  }
  token(c, '12,34');
  status(c, reason, {sdAvailable: false});
  assert.equal(row.action.disabled, true);
  status(c, reason, {countsReady: false});
  assert.equal(row.action.disabled, true);
  status(c, reason, {boot: 'new boot'});
  assert.equal(row.action.disabled, true);
  token(c, '55,66');
  assert.equal(row.action.disabled, false);
  await card.acknowledge(c);
  clock.ms += 91000;
  await card.acknowledge(c);
  assert.equal(sends.length, 0);
  status(c, reason);
  assert.equal(row.action.disabled, true);
  token(c, '55,66');
  card.disconnected();
  assert.equal(row.action.disabled, true);
  status(c, reason);
  token(c, '55,66');
  card.ha.user.is_admin = false;
  await card.acknowledge(c);
  assert.equal(sends.length, 0);
});

test('a missing confirmation times out, while Car can act independently of Gate', async () => {
  const {card, status, token, sends, clock} = fixture();
  const c = 'CarCounter';
  status(c, 'PASSAGE_LOG_LENGTH_CHANGED');
  token(c, '12,34');
  await card.acknowledge(c);
  await card.acknowledge(c);
  assert.equal(sends[0][2].topic, 'msb/traffic/CarCounter/Config/ackStorageRecovery');
  clock.ms += 91000;
  card.render();
  assert.match(card.rows[c].feedback.textContent, /No confirmation/);
  assert.equal(card.rows[c].action.disabled, true);
});
