// Show Administration reads the counter's existing MQTT contract through the
// logged-in HA session. Opening the card subscribes only; a click sends the command.
const counters = {CarCounter: 'Car', GateCounter: 'Gate'};
const prefix = 'msb/traffic/';
const freshMs = 90000; // Three nominal 30-second telemetry intervals.
const topicNames = ['status', 'sdRecoveryAcknowledgement'];

function emptyReading() {
  return {status: null, statusAt: 0, token: '', tokenAt: 0, review: '', pending: 0, message: ''};
}

class MSBCounterRecovery extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.rows = {};
    this.readings = {};
    this.reset();
    this.disconnected = () => { this.reset(); this.render(); };
  }

  reset() {
    for (const id of Object.keys(counters)) this.readings[id] = emptyReading();
  }

  setConfig() {
    if (this.shadowRoot.firstChild) return;
    // Only static markup goes into innerHTML. All counter values use textContent.
    this.shadowRoot.innerHTML = `
      <style>
        ha-card {display:block;padding:16px;color:var(--primary-text-color)}
        h2 {margin:0 0 8px;font-size:1.25rem} p {margin:0 0 10px}
        section {border-top:1px solid var(--divider-color);padding:12px 0 0;margin-top:12px}
        h3 {font-size:1rem;margin:0 0 4px} .detail {color:var(--secondary-text-color);overflow-wrap:anywhere}
        button {font:inherit;color:var(--primary-color);background:transparent;border:1px solid currentColor;
          border-radius:6px;padding:7px 12px;min-height:40px;cursor:pointer}
        button:disabled {color:var(--disabled-text-color);cursor:default}
        button + button {margin-inline-start:8px}
        [role=status]:not(:empty) {margin-top:6px}
      </style>
      <ha-card><h2>Counter SD recovery</h2>
      <p>When records are held, check the affected counter’s SD card and back up and review its passage log, show reports and closing count. Car uses EnterLog.csv. Gate uses ExitLog.csv.</p>
      <p>Leave the counter powered for verification from midnight to 6 a.m. park time. Once it is ready, acknowledge the counter you reviewed. Counts stay intact. Journal space is released during overnight cleanup.</p>
      </ha-card>`;
    for (const [id, label] of Object.entries(counters)) {
      const row = document.createElement('section');
      row.innerHTML = '<h3></h3><p class="detail"></p><button></button><button hidden>Cancel</button><div role="status"></div>';
      row.querySelector('h3').textContent = label + ' Counter';
      const [action, cancel] = row.querySelectorAll('button');
      action.onclick = () => this.acknowledge(id);
      cancel.onclick = () => { this.readings[id].review = ''; this.render(); };
      this.rows[id] = {detail: row.querySelector('p'), action, cancel, feedback: row.querySelector('[role=status]')};
      this.shadowRoot.querySelector('ha-card').append(row);
    }
    this.render();
  }

  set hass(value) {
    this.ha = value;
    this.connect();
  }

  connectedCallback() {
    this.connect();
    this.clock = setInterval(() => this.render(), 3000);
  }

  disconnectedCallback() {
    clearInterval(this.clock);
    this.detach();
  }

  detach() {
    if (this.connection) this.connection.removeEventListener('disconnected', this.disconnected);
    this.connection = null;
    // A subscription can still be awaiting HA's response when the view closes.
    for (const subscription of this.subscriptions || []) {
      subscription.then(unsubscribe => unsubscribe()).catch(() => {});
    }
    this.subscriptions = [];
    this.reset();
    this.error = '';
  }

  connect() {
    const connection = this.ha?.connection;
    if (!this.isConnected || !connection) return;
    if (this.ha.user?.is_admin !== true) {
      this.detach();
      this.error = 'Sign in with a Home Assistant administrator account.';
      this.render();
      return;
    }
    if (this.connection === connection) return;
    this.detach();
    this.connection = connection;
    connection.addEventListener('disconnected', this.disconnected);
    const subscriptions = this.subscriptions;
    for (const id of Object.keys(counters)) {
      for (const name of topicNames) {
        const topic = prefix + id + '/System/' + name;
        const subscription = connection.subscribeMessage(event => {
          if (this.subscriptions === subscriptions && event.topic === topic) this.receive(id, name, event);
        }, {type: 'mqtt/subscribe', topic, qos: 0});
        subscriptions.push(subscription);
        subscription.catch(() => {
          if (this.subscriptions !== subscriptions) return;
          this.error = 'Home Assistant could not subscribe to counter status. Check MQTT and reopen this view.';
          this.render();
        });
      }
    }
    this.render();
  }

  receive(id, name, event) {
    const r = this.readings[id];
    const live = event.retain === false;
    if (name === 'status') {
      let status;
      try { status = JSON.parse(event.payload); } catch { status = null; }
      if (!status || status.device !== 'esp' + id || !status.boot || typeof status.sdRecoveryReason !== 'string') {
        this.readings[id] = emptyReading();
      } else {
        if (r.status && status.boot !== r.status.boot) Object.assign(r, emptyReading());
        const previousReason = r.status?.sdRecoveryReason;
        r.status = status;
        r.statusAt = live ? Date.now() : 0;
        if (live && r.pending && status.sdRecoveryReason === '' && status.sdAvailable === true && status.countsReady === true) {
          r.pending = 0;
          r.message = 'Confirmed by ' + counters[id] + ' Counter. Storage warning cleared. You can dismiss the matching HA storage notice.';
        } else if (live && previousReason !== status.sdRecoveryReason && !r.pending) {
          r.message = '';
        }
      }
    } else {
      // A retained replay is useful for display but cannot authorize an action.
      const token = live && /^[1-9][0-9]{0,9},[1-9][0-9]{0,9}$/.test(event.payload) ? event.payload : '';
      if (token !== r.token) {
        r.review = '';
        if (token && !r.pending) r.message = '';
      }
      r.token = token;
      r.tokenAt = live ? Date.now() : 0;
    }
    this.render();
  }

  canAcknowledge(r) {
    const now = Date.now();
    return !this.error && this.connection?.connected && this.ha?.user?.is_admin === true &&
      r.statusAt && now - r.statusAt < freshMs && r.token && now - r.tokenAt < freshMs &&
      r.status.sdAvailable === true && r.status.countsReady === true &&
      r.status.mqttState === 'CONNECTED' && r.status.sdRecoveryReason &&
      r.status.sdRecoveryReason !== 'SD_RECOVERY_STATE_UNAVAILABLE' && !r.pending;
  }

  async acknowledge(id) {
    const r = this.readings[id];
    if (!this.canAcknowledge(r)) { r.review = ''; this.render(); return; }
    if (r.review !== r.token) { r.review = r.token; this.render(); return; }
    const token = r.review;
    r.review = '';
    r.pending = Date.now();
    r.message = 'Waiting for confirmation from ' + counters[id] + ' Counter…';
    this.render();
    try {
      await this.ha.callService('mqtt', 'publish', {
        topic: prefix + id + '/Config/ackStorageRecovery', payload: token, qos: 0, retain: false
      });
    } catch {
      if (r.pending) {
        r.message = 'Home Assistant could not confirm sending the request. Check the counter status.';
        r.pending = 0;
      }
      this.render();
    }
  }

  render() {
    const now = Date.now();
    for (const [id, row] of Object.entries(this.rows)) {
      const r = this.readings[id];
      const s = r.status;
      const current = this.connection?.connected && r.statusAt && now - r.statusAt < freshMs;
      if (r.pending && now - r.pending >= freshMs) {
        r.pending = 0;
        r.message = 'No confirmation received. Check the current status before trying again.';
      }
      const enabled = !!this.canAcknowledge(r);
      if (!enabled) r.review = '';
      let detail;
      if (this.error) detail = this.error;
      else if (!current) detail = 'Waiting for a live counter report. Reports normally arrive every 30 seconds.';
      else if (!s.sdAvailable) detail = 'SD card unavailable. Inspect the card.';
      else if (!s.countsReady) detail = 'Waiting for the counter to restore counts.';
      else if (s.mqttState !== 'CONNECTED') detail = 'Waiting for the counter to confirm its broker connection.';
      else if (s.sdRecoveryReason) {
        const reason = s.sdRecoveryReason === 'PREBOOT_PASSAGE_UNCONFIRMED' ? 'Pre-reboot passage unverified' : s.sdRecoveryReason;
        detail = reason + ' · ' + (enabled ? 'Verified recovery is ready for review.' :
          r.pending ? 'Acknowledgement sent.' : 'Records held. Awaiting verified recovery.');
      } else detail = s.journalHealth === 'OK' ? 'No active SD recovery warning.' : 'Journal status: ' + s.journalHealth;
      if (current && Number.isInteger(s.journalFreeRecords)) detail += ' Free journal records: ' + s.journalFreeRecords + '.';
      row.detail.textContent = detail;
      row.action.disabled = !enabled;
      row.action.textContent = r.review ? 'Confirm ' + counters[id] + ' recovery' : 'Acknowledge ' + counters[id] + ' recovery';
      row.cancel.hidden = !r.review;
      row.feedback.textContent = r.review ? 'Confirm you have backed up and reviewed this counter’s evidence.' : r.message;
    }
  }

  getCardSize() { return 6; }
}

if (!customElements.get('msb-counter-recovery')) customElements.define('msb-counter-recovery', MSBCounterRecovery);
