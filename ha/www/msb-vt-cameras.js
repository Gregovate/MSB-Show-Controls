// GAL 2026-12-18 | Each admin session opens its own VT feeds on demand.
class MsbVtCameras extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: "open"}).innerHTML = `
      <style>
        :host {display:block}
        summary {cursor:pointer;padding:16px;font-weight:600}
        summary:focus-visible {outline:2px solid var(--primary-color)}
        #body:not(:empty) {padding:0 12px 12px}
      </style>
      <ha-card><details><summary></summary><div id="body"></div></details></ha-card>`;
    this.panel = this.shadowRoot.querySelector("details");
    this.body = this.shadowRoot.querySelector("#body");
    this.generation = 0;
    this.panel.ontoggle = () => this.renderGrid();
  }

  setConfig(config) {
    this.config = config;
    this.shadowRoot.querySelector("summary").textContent = config.title;
    this.renderGrid();
  }

  set hass(value) {
    this.state = value;
    if (this.grid) this.grid.hass = value;
  }

  disconnectedCallback() {
    this.panel.open = false;
    this.renderGrid();
  }

  async renderGrid() {
    // Invalidate a pending helper load if the user closes or leaves the tab.
    const current = ++this.generation;
    this.grid = null;
    this.body.replaceChildren();
    if (!this.panel.open || !this.isConnected || !this.config) return;
    this.body.textContent = "Loading cameras…";
    try {
      const helpers = await window.loadCardHelpers();
      if (current !== this.generation || !this.panel.open || !this.isConnected) return;
      this.grid = helpers.createCardElement(this.config.card);
      if (this.state) this.grid.hass = this.state;
      this.body.replaceChildren(this.grid);
    } catch {
      if (current === this.generation) this.body.textContent = "Unable to load cameras. Close and reopen to retry.";
    }
  }

  getCardSize() { return this.panel.open ? 5 : 1; }
}
if (!customElements.get("msb-vt-cameras")) customElements.define("msb-vt-cameras", MsbVtCameras);
