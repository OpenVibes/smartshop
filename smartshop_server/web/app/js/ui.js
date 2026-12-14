// Small DOM kit: h() builder, icons, toasts, modals, menus, formatting, money and sparklines.

export function h(tag, attrs, ...kids) {
  const [head, ...cls] = tag.split(".");
  const [name, id] = head.split("#");
  const el = document.createElement(name || "div");
  if (id) el.id = id;
  if (cls.length) el.className = cls.join(" ");
  if (attrs && (typeof attrs !== "object" || attrs instanceof Node || Array.isArray(attrs))) { kids.unshift(attrs); attrs = null; }
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2).toLowerCase(), v);
    else if (k === "class") el.className += (el.className ? " " : "") + v;
    else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
    else if (k === "html") el.innerHTML = v;
    else if (k in el && typeof v !== "string") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  add(el, kids);
  return el;
}
function add(el, kids) {
  for (const k of kids) {
    if (k === null || k === undefined || k === false) continue;
    if (Array.isArray(k)) add(el, k);
    else el.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
}
// append/prepend/replaceChildren skip null, undefined and false, so optional parts can be passed inline
for (const proto of [Element.prototype, DocumentFragment.prototype]) {
  for (const m of ["append", "prepend", "replaceChildren"]) {
    const orig = proto[m];
    proto[m] = function (...kids) { return orig.apply(this, kids.flat().filter((k) => k !== null && k !== undefined && k !== false)); };
  }
}
export const $ = (s, root = document) => root.querySelector(s);
export const $$ = (s, root = document) => [...root.querySelectorAll(s)];
export const clear = (el) => { while (el.firstChild) el.firstChild.remove(); return el; };

// ---- icons (stroke icons, 24 grid)
const P = {
  tag: '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="8.5" r="1.4"/>',
  cart: '<path d="M3 4h2.5l2.2 11h10.6L20.5 8H7"/><circle cx="9.5" cy="19.5" r="1.4"/><circle cx="17" cy="19.5" r="1.4"/>',
  heart: '<path d="M12 20s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.2a4.3 4.3 0 0 1 7.5 2.6C19.5 15.4 12 20 12 20z"/>',
  heartfill: '<path d="M12 20s-7.5-4.6-7.5-10.2A4.3 4.3 0 0 1 12 7.2a4.3 4.3 0 0 1 7.5 2.6C19.5 15.4 12 20 12 20z" fill="currentColor"/>',
  store: '<path d="M4 9l1.5-5h13L20 9M4 9v11h16V9M4 9h16M9 20v-6h6v6"/>',
  ext: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
  refresh: '<path d="M20 12a8 8 0 1 1-2.3-5.7M20 4v4h-4"/>',
  grid: '<rect x="4" y="4" width="7" height="7" rx="1"/><rect x="13" y="4" width="7" height="7" rx="1"/><rect x="4" y="13" width="7" height="7" rx="1"/><rect x="13" y="13" width="7" height="7" rx="1"/>',
  list: '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
  agent: '<rect x="5" y="8" width="14" height="11" rx="3"/><path d="M12 4v4M9 13h.01M15 13h.01M9.5 16.5h5"/>',
  inbox: '<path d="M4 13l2.5-8h11L20 13v6H4zM4 13h5l1 2h4l1-2h5"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16zM14 6l4 4"/>',
  drop: '<path d="M12 5v14M6 13l6 6 6-6"/>',
  box: '<path d="M4 8l8-4 8 4v9l-8 4-8-4z"/><path d="M4 8l8 4 8-4M12 12v9"/>',
  pin: '<path d="M12 21s-6-5.3-6-11a6 6 0 0 1 12 0c0 5.7-6 11-6 11z"/><circle cx="12" cy="10" r="2"/>',
  checkcircle: '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7L16 10"/>',
  pause: '<path d="M8 5v14M16 5v14"/>',
  play: '<path d="M7 5v14l12-7z" fill="currentColor" stroke="none"/>',
  playall: '<path d="M5 5v14l9-7zM14 5v14l7-7z" fill="currentColor" stroke="none"/>',
  stop: '<rect x="6" y="6" width="12" height="12" rx="1.5" fill="currentColor" stroke="none"/>',
  restart: '<path d="M4 12a8 8 0 1 0 2.3-5.7M4 4v4h4"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  x: '<path d="M6 6l12 12M18 6L6 18"/>',
  up: '<path d="M12 19V5M6 11l6-6 6 6"/>',
  down: '<path d="M12 5v14M6 13l6 6 6-6"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
  more: '<circle cx="5" cy="12" r="1.4" fill="currentColor"/><circle cx="12" cy="12" r="1.4" fill="currentColor"/><circle cx="19" cy="12" r="1.4" fill="currentColor"/>',
  nb: '<path d="M6 3h10l3 3v15H6zM9 8h6M9 12h6M9 16h4"/>',
  folder: '<path d="M3 6h6l2 2h10v11H3z"/>',
  flask: '<path d="M9 3h6M10 3v6L4.5 19a1.3 1.3 0 0 0 1.2 2h12.6a1.3 1.3 0 0 0 1.2-2L14 9V3"/><path d="M7.5 14h9"/>',
  runs: '<path d="M4 6h16M4 12h16M4 18h10"/>',
  model: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/>',
  chip: '<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
  laptop: '<rect x="4" y="5" width="16" height="11" rx="1.5"/><path d="M2 19h20"/>',
  server: '<rect x="3" y="4" width="18" height="7" rx="1.5"/><rect x="3" y="13" width="18" height="7" rx="1.5"/><path d="M7 7.5h.01M7 16.5h.01"/>',
  cloud: '<path d="M7 18a5 5 0 1 1 1-9.9A6 6 0 0 1 19.5 10 4 4 0 0 1 18 18z"/>',
  k: '<path d="M7 4v16M17 4l-8 8 8 8"/>',
  search: '<circle cx="11" cy="11" r="6.5"/><path d="M20 20l-4-4"/>',
  sparkle: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6"/>',
  copy: '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a1 1 0 0 0-1-1H5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h3"/>',
  download: '<path d="M12 4v11M7 10l5 5 5-5M5 20h14"/>',
  upload: '<path d="M12 20V9M7 14l5-5 5 5M5 4h14"/>',
  star: '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8L3.5 9.7l5.9-.9z"/>',
  starfill: '<path d="M12 3.5l2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8L3.5 9.7l5.9-.9z" fill="currentColor"/>',
  file: '<path d="M6 3h8l4 4v14H6zM14 3v4h4"/>',
  img: '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="1.8"/><path d="M21 16l-5-5-9 8"/>',
  history: '<path d="M3 12a9 9 0 1 0 3-6.7M3 4v4h4M12 7v5l3 2"/>',
  text: '<path d="M5 6h14M12 6v13M9 19h6"/>',
  code: '<path d="M8 8l-4 4 4 4M16 8l4 4-4 4"/>',
  bolt: '<path d="M13 3L5 14h6l-1 7 8-11h-6z"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3"/>',
  undo: '<path d="M9 14L4 9l5-5M4 9h10a6 6 0 0 1 0 12h-3"/>',
  check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  side: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/>',
  compare: '<path d="M4 19V9M10 19V5M16 19v-7M22 19H2"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1"/>',
  terminal: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M13 15h4"/>',
  grip: '<circle cx="9" cy="6" r="1.2" fill="currentColor"/><circle cx="15" cy="6" r="1.2" fill="currentColor"/><circle cx="9" cy="12" r="1.2" fill="currentColor"/><circle cx="15" cy="12" r="1.2" fill="currentColor"/><circle cx="9" cy="18" r="1.2" fill="currentColor"/><circle cx="15" cy="18" r="1.2" fill="currentColor"/>',
};
export function icon(name, cls = "") {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 24 24");
  s.setAttribute("width", "16");          // a sane default; CSS classes size it where it matters
  s.setAttribute("height", "16");
  s.setAttribute("fill", "none");
  s.setAttribute("stroke", "currentColor");
  s.setAttribute("stroke-width", "1.8");
  s.setAttribute("stroke-linecap", "round");
  s.setAttribute("stroke-linejoin", "round");
  if (cls) s.setAttribute("class", cls);
  s.innerHTML = P[name] || "";
  return s;
}
export const btn = (label, onclick, cls = "", ic) => h("button.btn" + (cls ? "." + cls.split(" ").join(".") : ""), { onclick, type: "button" }, ic ? icon(ic) : null, label);
export const ibtn = (ic, title, onclick) => h("button.iconbtn", { title, "aria-label": title, onclick, type: "button" }, icon(ic));

// ---- toasts
export function toast(msg, { bad = false, action, ms = 4200 } = {}) {
  const root = document.getElementById("toasts");
  const t = h("div.toast" + (bad ? ".bad" : ""), h("span", msg),
    action ? h("button.btn.sm", { onclick: () => { action.fn(); t.remove(); } }, action.label) : null);
  root.append(t);
  setTimeout(() => t.remove(), ms);
}
export const fail = (e) => toast(e?.message || String(e), { bad: true });

// ---- modal
export function modal({ title, body, actions = [], wide = false, onclose }) {
  const close = () => { scrim.remove(); document.removeEventListener("keydown", key); onclose?.(); };
  const key = (e) => { if (e.key === "Escape") { e.stopPropagation(); close(); } };
  const foot = h("footer", actions.map((a) => {
    const b = btn(a.label, async () => {
      if (!a.fn) return close();
      b.disabled = true;
      try { if ((await a.fn(close)) !== false) close(); } catch (e) { fail(e); } finally { b.disabled = false; }
    }, a.cls || "");
    return b;
  }));
  const box = h("div.modal" + (wide ? ".wide" : ""), { role: "dialog", "aria-modal": "true" },
    h("header", title), h("div.content", body), actions.length ? foot : null);
  const scrim = h("div.scrim", { onmousedown: (e) => { if (e.target === scrim) close(); } }, box);
  document.body.append(scrim);
  document.addEventListener("keydown", key);
  setTimeout(() => box.querySelector("input,textarea,select")?.focus(), 20);
  return { close, box };
}
export function confirmBox(title, text, okLabel = "Delete", cls = "primary") {
  return new Promise((res) => modal({ title, body: h("p.muted", text), onclose: () => res(false),
    actions: [{ label: "Cancel" }, { label: okLabel, cls, fn: () => { res(true); } }] }));
}
export function promptBox(title, label, value = "", okLabel = "Save") {
  return new Promise((res) => {
    const inp = h("input.text", { value });
    let done = false;
    const m = modal({ title, body: h("label.field", h("span", label), inp), onclose: () => { if (!done) res(null); },
      actions: [{ label: "Cancel" }, { label: okLabel, cls: "primary", fn: () => { done = true; res(inp.value.trim()); } }] });
    inp.addEventListener("keydown", (e) => { if (e.key === "Enter") { done = true; res(inp.value.trim()); m.close(); } });
  });
}

// ---- popup menu anchored to an element
export function menu(anchor, items) {
  document.querySelector(".menu")?.remove();
  const m = h("div.menu", { role: "menu" });
  for (const it of items) {
    if (it === "-") m.append(h("hr"));
    else if (it.label && !it.fn && it.heading) m.append(h("div.lbl", it.label));
    else m.append(h("button", { disabled: it.disabled, onclick: () => { m.remove(); it.fn(); } },
      it.icon ? (it.icon instanceof Node ? it.icon : icon(it.icon)) : null, h("span.grow", it.label, it.sub ? h("div.sub", it.sub) : null),
      it.hint ? h("span.faint.mono", it.hint) : null));
  }
  document.body.append(m);
  const r = anchor.getBoundingClientRect();
  const w = m.offsetWidth, hh = m.offsetHeight;
  m.style.left = Math.max(8, Math.min(r.left, innerWidth - w - 8)) + "px";
  m.style.top = (r.bottom + hh + 8 > innerHeight ? Math.max(8, r.top - hh - 4) : r.bottom + 4) + "px";
  const off = (e) => { if (!m.contains(e.target)) { m.remove(); document.removeEventListener("mousedown", off, true); } };
  setTimeout(() => document.addEventListener("mousedown", off, true));
  return m;
}

// ---- formatting
export function ago(iso) {
  if (!iso) return "never";
  const s = (Date.now() - Date.parse(iso)) / 1000;
  if (s < 45) return "just now";
  if (s < 3600) return Math.round(s / 60) + " min ago";
  if (s < 86400) return Math.round(s / 3600) + " h ago";
  if (s < 86400 * 7) return Math.round(s / 86400) + " d ago";
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short" });
}
export function dur(s) {
  if (s === null || s === undefined) return "";
  s = Math.max(0, Math.round(s));
  if (s < 60) return s + "s";
  if (s < 3600) return Math.floor(s / 60) + "m " + String(s % 60).padStart(2, "0") + "s";
  return Math.floor(s / 3600) + "h " + String(Math.floor(s % 3600 / 60)).padStart(2, "0") + "m";
}
export function bytes(n) {
  if (!n && n !== 0) return "";
  const u = ["B", "KB", "MB", "GB", "TB"];
  let i = 0;
  while (n >= 1000 && i < u.length - 1) { n /= 1000; i++; }
  return (i ? n.toFixed(n < 10 ? 1 : 0) : n) + " " + u[i];
}
export function num(v) {
  if (typeof v !== "number" || !isFinite(v)) return v === undefined || v === null ? "" : String(v);
  const a = Math.abs(v);
  if (a !== 0 && (a < 1e-3 || a >= 1e6)) return v.toExponential(2);
  if (Number.isInteger(v)) return v.toLocaleString();
  return v.toFixed(a < 1 ? 4 : a < 100 ? 3 : 1).replace(/\.?0+$/, "");
}
export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export function copy(text, what = "Copied") {
  navigator.clipboard.writeText(text).then(() => toast(what), () => toast("Couldn't copy", { bad: true }));
}
export function statusEl(s) { return h("span.status", h("span.dot." + String(s).replace(/\s/g, "-")), s); }
export function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; }

// ---- money: Indian digit grouping for INR, the locale's for others
const fmts = {};
export function money(v, cur = "INR", { short = false } = {}) {
  if (v === null || v === undefined || v === "") return "—";
  const key = cur + short;
  if (!fmts[key]) {
    try {
      fmts[key] = new Intl.NumberFormat(cur === "INR" ? "en-IN" : undefined, { style: "currency", currency: cur || "INR",
        maximumFractionDigits: short ? 1 : 0, notation: short ? "compact" : "standard" });
    } catch { fmts[key] = { format: (n) => `${cur} ${Math.round(n).toLocaleString()}` }; }
  }
  return fmts[key].format(v);
}
export function pct(a, b) { return b ? Math.round((1 - a / b) * 100) : 0; }

// ---- sparkline of a price history: [{price, at}]
export function spark(points, { w = 120, h = 30, cls = "" } = {}) {
  const NS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.setAttribute("width", w); svg.setAttribute("height", h);
  svg.setAttribute("class", "spark " + cls);
  if (!points || points.length < 2) return svg;
  const t = points.map((p) => Date.parse(p.at)), v = points.map((p) => p.price);
  const t0 = Math.min(...t), t1 = Math.max(Date.now(), ...t), lo = Math.min(...v), hi = Math.max(...v);
  const x = (i) => 2 + (w - 4) * (t1 === t0 ? 0 : (t[i] - t0) / (t1 - t0));
  const y = (i) => hi === lo ? h / 2 : 3 + (h - 6) * (1 - (v[i] - lo) / (hi - lo));
  let d = `M${x(0)},${y(0)}`;
  for (let i = 1; i < v.length; i++) d += `H${x(i)}V${y(i)}`;
  d += `H${w - 2}`;
  const path = document.createElementNS(NS, "path");
  path.setAttribute("d", d);
  svg.append(path);
  const dot = document.createElementNS(NS, "circle");
  dot.setAttribute("cx", w - 2); dot.setAttribute("cy", y(v.length - 1)); dot.setAttribute("r", 2.4);
  svg.append(dot);
  return svg;
}

// stores get a monogram chip with a colour from their name (no store logos)
export function storeChip(name) {
  let hsh = 0;
  for (const c of name || "?") hsh = (hsh * 31 + c.charCodeAt(0)) >>> 0;
  const hue = hsh % 360;
  return h("span.store-chip", { style: { background: `hsl(${hue} 32% 24%)`, color: `hsl(${hue} 70% 80%)` }, title: name },
    (name || "?").replace(/[^A-Za-z0-9]/g, "").slice(0, 1).toUpperCase());
}
