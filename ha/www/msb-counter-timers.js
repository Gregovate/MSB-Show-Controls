// A helper change immediately triggers the existing settings automation. Keep
// edits local to this card until the administrator confirms one exact change.
const helpers = {
  car: ['input_number.enter_cardetectms', 'input_number.enter_stuck_timeout_s'],
  gate: ['input_number.exit_cardetectms', 'input_number.gate_stuck_timeout_s'],
};
const fields = [
  {label: 'Beam A detect time', unit: 'ms', min: 0, max: 3000},
  {label: 'Stuck beam alarm', unit: 's', min: 5, max: 300},
];

class MSBCounterTimers extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'});
    this.lock = () => this.finish();
    this.onVisibility = () => { if (document.hidden) this.lock(); };
  }

  setConfig({counter}) {
    if (counter !== 'car' && counter !== 'gate') throw new Error('Select car or gate.');
    this.lock();
    this.ids = helpers[counter];
    this.name = counter === 'car' ? 'Car' : 'Gate';
    // No entity data, helper values or operator input go into HTML.
    this.shadowRoot.innerHTML = `
      <style>
        ha-card {display:block;padding:16px;color:var(--primary-text-color)}
        h2 {font-size:1.25rem;font-weight:500;margin:0}
        header,.row,.actions {display:flex;align-items:center;flex-wrap:wrap;gap:8px}
        header,.row {justify-content:space-between}
        header span,small {color:var(--secondary-text-color);font-size:.9em}
        ha-icon {--mdc-icon-size:16px;vertical-align:middle}
        .row {border-top:1px solid var(--divider-color);padding-top:10px;margin-top:10px}
        .row span {flex:1 1 8em}
        output {font-variant-numeric:tabular-nums;font-weight:600;white-space:nowrap}
        button,input {font:inherit;color:var(--primary-text-color);background:transparent;
          border:1px solid var(--divider-color);border-radius:8px;min-height:42px;padding:0 12px}
        button {cursor:pointer}
        button:disabled {opacity:.5;cursor:default}
        #confirm {background:var(--primary-color);color:var(--text-primary-color,white);border:0}
        input {width:5em;text-align:right;margin:6px 4px 6px 0}
        label,small {display:block}
        .actions {margin-top:12px}
        p {margin:12px 0 0;line-height:1.45}
        p:empty,[hidden] {display:none}
      </style>
      <ha-card>
        <header><h2></h2><span><ha-icon icon="mdi:lock-outline"></ha-icon> Locked</span></header>
        <div class="row"><span></span><output></output><button type="button">Edit</button></div>
        <div class="row"><span></span><output></output><button type="button">Edit</button></div>
        <section hidden>
          <div id="editor">
            <p><label for="draft"></label></p>
            <input id="draft" type="text" inputmode="numeric" autocomplete="off">
            <span id="unit"></span><small></small>
          </div>
          <p id="preview" aria-live="polite"></p>
          <div class="actions">
            <button id="review">Review</button><button id="cancel">Cancel</button>
            <button id="confirm" hidden>Confirm change</button>
          </div>
        </section>
        <p id="status" role="status"></p>
      </ha-card>`;
    this.find('h2').textContent = this.name + ' timers';
    this.rows = [...this.shadowRoot.querySelectorAll('.row')];
    this.rows.forEach((row, i) => {
      row.querySelector('span').textContent = fields[i].label;
      const button = row.querySelector('button');
      button.setAttribute('aria-label', 'Edit ' + this.name + ' ' + fields[i].label);
      button.onclick = () => this.edit(i);
    });
    this.find('#cancel').onclick = this.lock;
    this.find('#review').onclick = () => this.review();
    this.find('#confirm').onclick = () => this.confirm();
    this.find('section').onkeydown = e => { if (e.key === 'Escape') this.lock(); };
    this.render();
  }

  find(selector) { return this.shadowRoot.querySelector(selector); }

  connectedCallback() {
    document.addEventListener('visibilitychange', this.onVisibility);
    this.render();
  }

  disconnectedCallback() {
    document.removeEventListener('visibilitychange', this.onVisibility);
    this.lock();
  }

  set hass(hass) {
    this.ha = hass;
    // Ignore unrelated HA updates so typing and focus survive a heartbeat.
    if (this.draft && !this.current()) this.finish('Settings changed or disconnected. Edit cancelled.');
    else this.render();
  }

  reading(i) {
    const entity = this.ha?.states?.[this.ids[i]];
    const value = entity?.state?.trim() ? Number(entity.state) : NaN;
    if (!Number.isFinite(value)) return null;
    const {min, max, step} = entity.attributes;
    const valid = [min, max, step].every(Number.isFinite) && min <= max && step > 0;
    // Intersect the helper's own limits with the operating-settings contract.
    return {value, valid, origin: min, step, min: Math.max(min, fields[i].min),
      max: Math.min(max, fields[i].max), stamp: entity.last_changed};
  }

  get admin() {
    return this.ha?.user?.is_admin === true && this.ha.connected !== false &&
      this.ha.connection?.connected !== false;
  }

  render() {
    if (!this.rows) return;
    this.rows.forEach((row, i) => {
      const data = this.reading(i);
      const text = data ? data.value + ' ' + fields[i].unit : 'Unavailable';
      const output = row.querySelector('output');
      if (output.textContent !== text) output.textContent = text;
      const button = row.querySelector('button');
      button.hidden = !this.admin || !!this.draft || !!this.pending;
      button.disabled = !data?.valid || data.min > data.max;
    });
    this.find('header span').hidden = !!this.draft;
    this.find('section').hidden = !this.draft;
  }

  edit(i) {
    const data = this.reading(i);
    if (!this.admin || this.draft || this.pending || !data?.valid || data.min > data.max) return;
    this.draft = {i, data, user: this.ha.user.id, connection: this.ha.connection, until: Date.now() + 60000};
    this.draft.connection?.addEventListener?.('disconnected', this.lock);
    this.timer = setTimeout(() => this.finish('Edit expired. No change sent.'), 60000);
    this.find('#status').textContent = '';
    this.find('label').textContent = this.name + ' · ' + fields[i].label;
    this.find('#unit').textContent = fields[i].unit;
    this.find('small').textContent = data.min + '–' + data.max + ' · Step ' + data.step + ' · Locks in 60 seconds';
    this.find('#editor').hidden = this.find('#review').hidden = false;
    this.find('#confirm').hidden = true;
    this.render();
    const input = this.find('#draft');
    input.value = String(data.value);
    input.focus();
    input.select();
  }

  current() {
    const d = this.draft;
    return d && this.admin && this.isConnected && !document.hidden && Date.now() < d.until &&
      this.ha.user.id === d.user && this.ha.connection === d.connection &&
      JSON.stringify(this.reading(d.i)) === JSON.stringify(d.data);
  }

  review() {
    if (!this.current()) return this.lock();
    const d = this.draft;
    const {value, min, max, origin, step} = d.data;
    const raw = this.find('#draft').value.trim();
    const next = Number(raw);
    const steps = (next - origin) / step;
    if (!/^\d+$/.test(raw) || next < min || next > max || Math.abs(steps - Math.round(steps)) > 1e-7) {
      this.find('#status').textContent = 'Enter a whole number within the range and step shown.';
      return;
    }
    if (value === next) return this.finish('Value unchanged.');
    d.next = next;
    const {label, unit} = fields[d.i];
    this.find('#status').textContent = '';
    this.find('#preview').textContent = this.name + ' · ' + label + ' — ' + value + ' ' + unit + ' → ' + next + ' ' + unit;
    this.find('#editor').hidden = this.find('#review').hidden = true;
    this.find('#confirm').hidden = false;
    this.find('#cancel').focus();
  }

  async confirm() {
    if (!this.draft) return;
    if (!this.current() || this.draft.next === undefined) return this.lock();
    const {i, next} = this.draft;
    this.pending = true;
    this.finish('Sending…'); // Close before the call so double clicks cannot resubmit.
    try {
      await this.ha.callService('input_number', 'set_value', {entity_id: this.ids[i], value: next});
      this.find('#status').textContent = 'Sent to Home Assistant. Check the displayed value.';
    } catch {
      this.find('#status').textContent = 'Change unconfirmed. Check the value before retrying.';
    } finally {
      this.pending = false;
      this.render();
    }
  }

  finish(message = '') {
    clearTimeout(this.timer);
    this.draft?.connection?.removeEventListener?.('disconnected', this.lock);
    this.draft = null;
    if (!this.rows) return;
    this.find('#draft').value = '';
    this.find('#preview').textContent = '';
    this.find('#status').textContent = message;
    this.render();
  }
}

if (!customElements.get('msb-counter-timers')) customElements.define('msb-counter-timers', MSBCounterTimers);
