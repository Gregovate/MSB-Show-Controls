// Run with Node, independent of the host timezone and without a live HA connection.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const code = fs.readFileSync(__dirname+"/../ha/www/msb-show-occupancy.js","utf8");
const {evening,Card} = new Function("HTMLElement","customElements",
  code+";return {evening,Card:ShowOccupancy}")(class {},{get:()=>true});
for (const [now,start,hours] of [
  ["2026-12-18T22:59Z","2026-12-17T23:00Z",5],
  ["2026-12-18T23:00Z","2026-12-18T23:00Z",0],
  ["2026-12-19T02:00Z","2026-12-18T23:00Z",3],
  ["2026-12-19T04:00Z","2026-12-18T23:00Z",5],
  ["2026-03-08T16:00Z","2026-03-07T23:00Z",5],
  ["2026-11-01T16:00Z","2026-10-31T22:00Z",5]
]) {
  const t = Date.parse(start);
  assert.deepEqual(evening(Date.parse(now)),{start:t,end:t+hours*3600000});
}
const card = new Card();
card.firstElementChild = {};
card.draw(["-1","unavailable","245"].map((state,i)=>({state,last_changed:new Date(i*3600000).toISOString()})),0,10800000);
const svg = card.firstElementChild.innerHTML;
assert.match(svg,/5 PM.*10 PM/s);
assert.match(svg,/H108.4M.*H245.2/);
assert.doesNotMatch(svg,/NaN/);
