// Wisconsin evening, independent of the viewing device's timezone.
// Before opening, keep the previous evening available for morning review.
const parkClock = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/Chicago", year: "numeric", month: "2-digit", day: "2-digit",
  hourCycle: "h23", hour: "2-digit", minute: "2-digit", second: "2-digit"
});
const hour = 3600000;
function wallTime(ms) {
  const p = Object.fromEntries(parkClock.formatToParts(ms).map(x => [x.type, +x.value]));
  return Date.UTC(p.year, p.month-1, p.day, p.hour, p.minute, p.second);
}
function evening(now) {
  const wall = wallTime(now);
  const target = Math.floor(wall/(24*hour))*24*hour + (wall % (24*hour) < 17*hour ? -7 : 17)*hour;
  // Resolve the offset at the selected evening, including DST change weekends.
  const guess = target + 6*hour;
  const start = guess + target - wallTime(guess);
  return {start, end: Math.min(now, start+5*hour)};
}

class ShowOccupancy extends HTMLElement {
  setConfig(config) { this.entity = config.entity; }
  getCardSize() { return 5; }
  set hass(value) {
    this.ha = value;
    if (this.isConnected && !this.timer) this.connectedCallback();
  }
  connectedCallback() {
    if (!this.ha || this.timer) return;
    this.innerHTML = "<ha-card style='display:block;padding:14px'>Loading occupancy…</ha-card>";
    this.timer = setInterval(() => this.refresh(), 30000);
    this.refresh();
  }
  disconnectedCallback() {
    clearInterval(this.timer);
    this.timer = null;
    this.loaded = null;
  }
  async refresh() {
    if (this.busy) return;
    const {start,end} = evening(Date.now());
    if (this.loaded === end) return;
    this.busy = true;
    try {
      const query = new URLSearchParams({filter_entity_id:this.entity,
        end_time:new Date(end).toISOString(), minimal_response:"1", no_attributes:"1"});
      const data = end === start ? [] : await this.ha.callApi("GET",
        "history/period/"+new Date(start).toISOString()+"?"+query);
      if (!this.isConnected) return;
      this.draw(data[0] || [], start, end);
      if (data[0]?.length) this.loaded = end;
    } catch {
      this.firstElementChild.textContent = "Occupancy history unavailable · retrying";
    } finally { this.busy = false; }
  }
  draw(rows,start,end) {
    // Keep missing readings as gaps. Never extend the trace into future hours.
    const points = rows.map(r => [Date.parse(r.last_changed || r.last_updated),
      r.state == null || r.state === "" ? NaN : Number(r.state)])
      .filter(([t]) => Number.isFinite(t) && t <= end);
    const values = points.map(p => p[1]).filter(Number.isFinite);
    const stride = Math.max(10, Math.ceil(Math.max(0,...values)/50)*10);
    const bottom = Math.floor(Math.min(0,...values)/stride)*stride;
    const top = 5*stride;
    const x = t => 40 + 342*Math.max(0,t-start)/(5*hour);
    const y = v => 12 + 150*(top-v)/(top-bottom);
    let path = "", grid = "", previous = NaN;
    for (const [t,v] of points) {
      if (Number.isFinite(previous)) path += "H"+x(t);
      if (Number.isFinite(v)) path += Number.isFinite(previous) ? "V"+y(v) : "M"+x(t)+" "+y(v);
      previous = v;
    }
    if (Number.isFinite(previous)) path += "H"+x(end);
    for (let i=0;i<=5;i++) {
      const left = x(start+i*hour);
      grid += `<path d="M${left} 12V162"/><text x="${left}" y="183">${5+i} PM</text>`;
    }
    for (let v=bottom;v<=top;v+=stride) {
      grid += `<path d="M40 ${y(v)}H382"/><text x="31" y="${y(v)+4}" text-anchor="end">${v}</text>`;
    }
    const date = new Date(start).toLocaleDateString("en-US",{timeZone:"America/Chicago",month:"short",day:"numeric"});
    this.firstElementChild.innerHTML = `<div style="font-size:1.18em">Cars in park · ${date} · 5–10 PM</div>
      <svg viewBox="0 0 410 192" style="display:block;width:100%;margin-top:8px" role="img" aria-label="Cars in park from 5 to 10 PM">
      <style>msb-show-occupancy g.grid path{stroke:currentColor;opacity:.18}msb-show-occupancy g.grid text{fill:currentColor;font-size:13px}</style>
      <g class="grid" text-anchor="middle">${grid}</g>
      <path fill="none" stroke="var(--primary-color,#4088ed)" stroke-width="2" d="${path}"/>
      ${values.length ? "" : '<text x="211" y="92" text-anchor="middle" fill="currentColor">No recorded occupancy</text>'}</svg>`;
  }
}
if (!customElements.get("msb-show-occupancy")) customElements.define("msb-show-occupancy",ShowOccupancy);
