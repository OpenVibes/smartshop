// App shell: sign-in, top bar, hash router, ⌘K palette, live events.
import { api, get, post, live } from "./api.js";
import { h, icon, clear, menu, toast, fail, $ } from "./ui.js";
import { state, loadCollections } from "./state.js";
import { mountTray, addProduct, askModal } from "./components.js";
import * as shop from "./pages/shop.js";
import * as product from "./pages/product.js";
import * as compare from "./pages/compare.js";
import * as asks from "./pages/asks.js";
import * as settings from "./pages/settings.js";

const app = document.getElementById("app");
let cleanup = null;

const ROUTES = [
  [/^\/?$/, (m) => shop.home(m)],
  [/^\/c\/([^/?]+)/, (m, p, q) => shop.collection(m, decodeURIComponent(p[1]), q)],
  [/^\/all\/?$/, (m, _p, q) => shop.all(m, q)],
  [/^\/favorites\/?$/, (m, _p, q) => shop.all(m, q, { favorites: true })],
  [/^\/p\/(\d+)/, (m, p) => product.page(m, p[1])],
  [/^\/compare\/?$/, (m) => compare.list(m)],
  [/^\/compare\/(new|\d+)/, (m, p, q) => compare.view(m, p[1], q)],
  [/^\/asks\/?$/, (m, _p, q) => asks.page(m, q)],
  [/^\/settings\/?(\w*)/, (m, p) => settings.page(m, p[1] || "account")],
];

function parse() {
  const raw = location.hash.replace(/^#/, "") || "/";
  const [path, qs] = raw.split("?");
  return { path, q: new URLSearchParams(qs || "") };
}
export const go = (hash) => { if (location.hash !== hash) location.hash = hash; else route(); };

async function route() {
  const { path, q } = parse();
  if (path === "/login") return authPage();
  if (!state.me || !$("#main")) return boot();
  document.querySelector(".menu")?.remove();
  document.querySelectorAll(".scrim").forEach((s) => s.remove());
  cleanup?.(); cleanup = null;
  const main = clear($("#main"));
  navOn(path);
  window.scrollTo(0, 0);
  for (const [re, fn] of ROUTES) {
    const m = path.match(re);
    if (m) {
      try { cleanup = (await fn(main, m, q)) || null; } catch (e) { console.error(e); main.append(h("div.page", h("div.empty", h("b", "That didn't load"), e.message))); }
      return;
    }
  }
  main.append(h("div.page", h("div.empty", h("b", "Nothing here"), h("a", { href: "#/" }, "Back to the shop"))));
}

// ---------------------------------------------------------------- sign in
async function authPage() {
  cleanup?.(); cleanup = null; live.stop();
  const st = await get("/auth/state").catch(() => ({}));
  const setup = !!st.needs_owner;
  const email = h("input.text", { type: "email", autocomplete: "username", required: true });
  const pass = h("input.text", { type: "password", autocomplete: setup ? "new-password" : "current-password", required: true, minlength: setup ? 10 : undefined });
  const name = h("input.text", { autocomplete: "name" });
  const err = h("div.err");
  const submit = h("button.btn.primary", { type: "submit", style: { width: "100%", justifyContent: "center", padding: "9px" } }, setup ? "Create the owner account" : "Sign in");
  const form = h("form", { onsubmit: async (e) => {
    e.preventDefault(); err.textContent = ""; submit.disabled = true;
    try {
      const body = { email: email.value.trim(), password: pass.value };
      if (setup) body.name = name.value.trim();
      await post(setup ? "/auth/register" : "/auth/login", setup ? body : { ...body, device: "web" });
      state.me = null;
      location.hash = "#/";
    } catch (x) { err.textContent = x.message; } finally { submit.disabled = false; }
  } },
    setup ? h("label.field", h("span", "Your name"), name) : null,
    h("label.field", h("span", "Email"), email),
    h("label.field", h("span", "Password"), pass),
    setup ? h("div.hint", { style: { marginTop: "-6px", marginBottom: "10px" } }, "At least 10 characters. This first account owns the shop.") : null,
    err, submit);
  clear(app).append(h("div.auth", h("div.box.stagger",
    h("div.logo", h("img", { src: "/app/icon-256.png", alt: "" }), h("div", h("h1", setup ? "Set up SmartShop" : "SmartShop"), h("div.slogan", "Every store on one card."))),
    h("div.card", { style: { padding: "20px" } }, form))));
  setTimeout(() => (setup ? name : email).focus(), 30);
}

// ---------------------------------------------------------------- shell
let booting = null;
function boot() {
  booting = booting || doBoot().finally(() => { booting = null; });
  return booting;
}
async function doBoot() {
  try { state.me = (await api("/auth/me")).user; }
  catch { state.me = null; if (!location.hash.startsWith("#/login")) location.hash = "#/login"; return authPage(); }
  try { const o = await get("/overview"); state.currency = o.currency; state.collections = o.collections; } catch (e) { fail(e); }
  if (!$("#main")) shell();
  live.start();
  setTimeout(route);
}

function navOn(path) {
  const sect = path === "/" || path.startsWith("/c/") ? "shop" : path.startsWith("/all") || path.startsWith("/favorites") || path.startsWith("/p/") ? "all"
    : path.startsWith("/compare") ? "compare" : path.startsWith("/asks") ? "asks" : "";
  document.querySelectorAll(".nav a").forEach((a) => a.classList.toggle("on", a.dataset.s === sect));
}

function shell() {
  const count = h("span.count");
  const setCount = async () => {
    try { const r = await get("/asks?status=open&limit=50"); count.textContent = r.asks.length ? String(r.asks.length) : ""; } catch {}
  };
  setCount();
  live.on("ask", setCount);
  const av = h("button.avatar", { title: state.me.email, onclick: () => menu(av, [
    { label: state.me.name, sub: state.me.email, icon: "tag", fn: () => go("#/settings/account") },
    "-",
    { label: "Favourites", icon: "heart", fn: () => go("#/favorites") },
    { label: "AI access (MCP, runner)", icon: "key", fn: () => go("#/settings/agents") },
    { label: "Activity", icon: "history", fn: () => go("#/settings/activity") },
    { label: "Settings", icon: "gear", fn: () => go("#/settings/account") },
    { label: "API docs", icon: "link", fn: () => window.open("/api/docs", "_blank") },
    "-",
    { label: "Sign out", icon: "x", fn: async () => { await post("/auth/logout").catch(() => {}); state.me = null; go("#/login"); } },
  ]) }, (state.me.name || state.me.email)[0].toUpperCase());
  const top = h("header#top",
    h("a.brand", { href: "#/" }, h("img", { src: "/app/icon-256.png", alt: "" }), h("span", "SmartShop")),
    h("nav.nav",
      h("a", { href: "#/", "data-s": "shop" }, "Shop"),
      h("a", { href: "#/all", "data-s": "all" }, "All products"),
      h("a", { href: "#/compare", "data-s": "compare" }, "Compare"),
      h("a", { href: "#/asks", "data-s": "asks" }, "Asks", count)),
    h("div.spacer"),
    h("button.search-btn", { onclick: palette, title: "Search everything (⌘K)" }, icon("search", "icon"), h("span.grow", { style: { textAlign: "left" } }, "Search products, collections…"), h("span.kbd", "⌘K")),
    h("button.btn.primary", { onclick: () => askModal(), title: "Ask an agent to find things" }, icon("agent"), "Ask"),
    av);
  clear(app).append(top, h("main#main"));
  mountTray();
  live.on("disconnected", () => toast("Lost the live connection, retrying…", { ms: 2500 }));
  live.on("ask", (e) => { if (e.status === "done" && !location.hash.startsWith("#/asks")) toast("An agent finished an ask.", { action: { label: "See it", fn: () => go("#/asks") } }); });
}

// ---------------------------------------------------------------- ⌘K palette
async function palette() {
  if (document.querySelector(".palette")) return;
  const inp = h("input", { placeholder: "Products, stores, collections, actions…", "aria-label": "Search" });
  const list = h("div.list");
  const box = h("div.modal.palette", inp, list);
  const scrim = h("div.scrim", { onmousedown: (e) => { if (e.target === scrim) close(); } }, box);
  const close = () => scrim.remove();
  document.body.append(scrim);
  inp.focus();
  await loadCollections().catch(() => {});
  const base = [
    ...state.collections.map((c) => ({ label: c.name, sub: `${c.products} items`, icon: "cart", k: "collection", go: "#/c/" + c.slug })),
    { label: "Ask an agent", icon: "agent", k: "action", fn: () => askModal() },
    { label: "Add a product from a link", icon: "link", k: "action", fn: () => addProduct() },
    { label: "All products", icon: "grid", k: "page", go: "#/all" },
    { label: "Favourites", icon: "heart", k: "page", go: "#/favorites" },
    { label: "Comparisons", icon: "compare", k: "page", go: "#/compare" },
    { label: "Asks", icon: "inbox", k: "page", go: "#/asks" },
    { label: "Connect an agent (MCP)", icon: "key", k: "action", go: "#/settings/agents" },
    { label: "Activity", icon: "history", k: "page", go: "#/settings/activity" },
  ];
  let found = [], items = [], hl = 0, seq = 0;
  const pick = (it) => { close(); if (it.fn) it.fn(); else go(it.go); };
  const search = async () => {
    const q = inp.value.trim(), my = ++seq;
    if (!q) { found = []; return draw(); }
    try {
      const r = await get("/products?limit=20&q=" + encodeURIComponent(q));
      if (my !== seq) return;
      found = r.products.map((p) => ({ label: p.name, sub: p.best ? `${p.best.seller} · ${new Intl.NumberFormat("en-IN", { style: "currency", currency: p.best.currency || "INR", maximumFractionDigits: 0 }).format(p.best.price)}` : "", img: p.image, k: "product", go: "#/p/" + p.id }));
    } catch { found = []; }
    draw();
  };
  const draw = () => {
    const q = inp.value.trim().toLowerCase();
    items = [...found, ...(q ? base.filter((i) => (i.label + " " + (i.sub || "")).toLowerCase().includes(q)) : base)].slice(0, 40);
    hl = Math.min(hl, Math.max(0, items.length - 1));
    list.replaceChildren(...items.map((it, i) => h("div.item" + (i === hl ? ".hl" : ""), { onclick: () => pick(it), onmousemove: () => { if (hl !== i) { hl = i; draw(); } } },
      it.k === "product" ? h("div.thumbm", it.img ? h("img", { src: it.img, alt: "" }) : icon("box")) : icon(it.icon, "icon"),
      h("span.ellipsis", it.label), it.sub ? h("span.faint.ellipsis", { style: { fontSize: "12.5px" } }, it.sub) : null, h("span.k", it.k))));
    if (!items.length) list.append(h("div.empty", { style: { padding: "20px", border: 0 } }, "No matches"));
    list.querySelector(".hl")?.scrollIntoView({ block: "nearest" });
  };
  let t;
  inp.addEventListener("input", () => { hl = 0; draw(); clearTimeout(t); t = setTimeout(search, 160); });
  inp.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { hl = Math.min(items.length - 1, hl + 1); draw(); e.preventDefault(); }
    else if (e.key === "ArrowUp") { hl = Math.max(0, hl - 1); draw(); e.preventDefault(); }
    else if (e.key === "Enter" && items[hl]) pick(items[hl]);
    else if (e.key === "Escape") close();
  });
  draw();
}

document.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k" && state.me) { e.preventDefault(); palette(); }
});
window.addEventListener("hashchange", route);
boot();
