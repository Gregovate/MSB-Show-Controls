// GAL 2026-12-18 | Exercise the card lifecycle without requesting real camera streams.
const assert = require("node:assert/strict");
const test = require("node:test");
let Card;
global.customElements = {get: () => undefined, define: (_, ctor) => { Card = ctor; }};
global.HTMLElement = class {
  attachShadow() {
    return this.shadowRoot = {querySelector: () => ({open:false, replaceChildren(item) {this.child=item;}})};
  }
};
require("../ha/www/msb-vt-cameras.js");
test("VT grid mounts only on demand and cannot reopen after a late response", async () => {
  const card = new Card();
  card.isConnected = true;
  let mounts = 0;
  const helpers = {createCardElement: () => ({id: ++mounts})};
  global.window = {loadCardHelpers: async () => helpers};
  card.setConfig({title:"VT", card:{type:"grid"}});
  card.hass = {version:1};
  assert.equal(mounts,0);
  card.panel.open = true;
  await card.panel.ontoggle();
  assert.equal(card.body.child.hass.version,1);
  card.hass = {version:2};
  assert.equal(card.body.child.hass.version,2);
  card.panel.open = false;
  await card.panel.ontoggle();
  assert.equal(card.body.child,undefined);
  let finish;
  window.loadCardHelpers = () => new Promise(r => { finish=r; });
  card.panel.open = true;
  const pending = card.panel.ontoggle();
  card.disconnectedCallback();
  finish(helpers);
  await pending;
  assert.equal(mounts,1);
  assert.equal(card.body.child,undefined);
});
