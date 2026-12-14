// Home (collections, agents at work, price drops), a collection, and all products.
import { get, post, patch, del, live } from "../api.js";
import { h, icon, money, clear, menu, btn, fail, toast, debounce, confirmBox, promptBox, modal } from "../ui.js";
import { state, loadCollections, setView } from "../state.js";
import { productsView, productCard, collectionCard, askCard, askModal, addProduct, go } from "../components.js";

export function onLive(types, fn) {
  const run = debounce(fn, 350);
  return live.on("*", (e) => { if (types.includes(e.type)) run(e); });
}

function runnersLine(runners) {
  const on = runners.filter((r) => r.online);
  if (on.length) return h("div.runners", h("span.ok", h("span.dot.live")), on.map((r) => h("span.r", h("b", r.name), r.agents.length ? " · " + r.agents.join(", ") : "")), h("span", "listening for asks"));
  return h("div.runners", h("span.faint", h("span.dot")), "No agent runner is online. Asks wait until one connects, or until an agent with SmartShop's MCP takes them.", h("a", { href: "#/settings/agents" }, "Connect one"));
}

// ---------------------------------------------------------------- home
export async function home(main) {
  const page = h("div.page");
  main.append(page);
  const quick = h("input", { placeholder: "Ask an agent: “Find accessories for my laptop home server, two stores each”" });
  const sendQuick = async () => {
    const text = quick.value.trim();
    if (!text) return askModal();
    try { await post("/asks", { prompt: text }); quick.value = ""; toast("Queued for an agent."); draw(); } catch (e) { fail(e); }
  };
  quick.addEventListener("keydown", (e) => { if (e.key === "Enter") sendQuick(); });
  const hero = h("div.hero.panel",
    h("div.ask-input", icon("agent"), quick, h("button.btn.primary", { onclick: sendQuick }, "Ask"), h("button.iconbtn", { title: "More options", onclick: () => askModal() }, icon("more"))),
    h("button.btn", { onclick: () => addProduct() }, icon("link"), "Add from a link"));
  const body = h("div");
  page.append(h("div.head", h("div.grow", h("h1", "Your shop"), h("div.sub", "Every store on one card. Agents add products while you're away; you compare and decide."))), hero, body);

  async function draw() {
    const o = await get("/overview");
    state.currency = o.currency;
    state.collections = o.collections;
    const parts = [];
    if (o.asks.length) {
      parts.push(h("h2.sec", "Agents at work", h("span.line"), h("a.btn.ghost.sm", { href: "#/asks" }, "All asks")),
        runnersLine(o.runners), h("div.work", o.asks.slice(0, 4).map((a) => askCard(a, { compact: true, onChange: draw }))));
    }
    parts.push(h("h2.sec", "Collections", h("span.line"), h("button.btn.ghost.sm", { onclick: newCollection }, icon("plus"), "New collection")));
    parts.push(h("div.cgrid.stagger", o.collections.map((c, i) => collectionCard(c, i)),
      h("div.ccard.new", { onclick: newCollection }, h("div", { style: { textAlign: "center" } }, icon("plus"), h("div", "New collection")))));
    if (o.drops.length) parts.push(h("h2.sec", "Prices that dropped", h("span.line")), h("div.hscroll.stagger", o.drops.map((p, i) => productCard(p, { i }))));
    if (o.deals.length) parts.push(h("h2.sec", "Below your target price", h("span.line")), h("div.hscroll.stagger", o.deals.map((p, i) => productCard(p, { i }))));
    if (!o.asks.length && o.recent_asks.length) {
      parts.push(h("h2.sec", "Recent asks", h("span.line"), h("a.btn.ghost.sm", { href: "#/asks" }, "All asks")), h("div.work", o.recent_asks.slice(0, 2).map((a) => askCard(a, { compact: true, onChange: draw }))));
    }
    body.replaceChildren(...parts);
  }
  await draw();
  return onLive(["product", "ask", "collection", "changed"], () => draw().catch(() => {}));
}

export async function newCollection() {
  const name = h("input.text", { placeholder: "e.g. Home Server" });
  const emoji = h("input.text", { placeholder: "🖥️", style: { width: "70px", textAlign: "center" } });
  const desc = h("input.text", { placeholder: "What it's for (optional)" });
  const budget = h("input.text", { type: "number", min: "0", placeholder: "Budget for all of it (optional)" });
  modal({ title: "New collection", body: [h("div.row", h("label.field", h("span", "Icon"), emoji), h("label.field.grow", h("span", "Name"), name)),
    h("label.field", h("span", "Description"), desc), h("label.field", h("span", "Budget"), budget)],
  actions: [{ label: "Cancel" }, { label: "Create", cls: "primary", fn: async () => {
    const r = await post("/collections", { name: name.value, emoji: emoji.value, description: desc.value, budget: budget.value ? +budget.value : null });
    await loadCollections();
    go("#/c/" + r.collection.slug);
  } }] });
}

// ---------------------------------------------------------------- toolbar shared by collection and all-products views
function toolbar(q, cats, onQ) {
  const search = h("input.text", { placeholder: "Search name, brand, store…", value: q.get("q") || "" });
  search.addEventListener("input", debounce(() => onQ("q", search.value.trim()), 250));
  const sort = h("select.text", { style: { width: "auto" }, onchange: () => onQ("sort", sort.value) },
    [["new", "Newest"], ["price", "Price: low to high"], ["price-desc", "Price: high to low"], ["spread", "Biggest price gap"], ["rating", "Rating"], ["name", "Name"]]
      .map(([v, l]) => h("option", { value: v, selected: (q.get("sort") || "new") === v }, l)));
  const st = q.get("status") || "";
  const status = h("div.seg", [["", "All"], ["shortlist", "Shortlist"], ["bought", "Bought"], ["idea", "Ideas"]].map(([v, l]) =>
    h("button" + (st === v ? ".on" : ""), { onclick: () => onQ("status", v) }, l)));
  const cat = q.get("category") || "";
  const chips = h("div.chips", cats.length > 1 ? [h("button.chip" + (!cat ? ".on" : ""), { onclick: () => onQ("category", "") }, "Everything"),
    ...cats.map((c) => h("button.chip" + (cat.toLowerCase() === c.name.toLowerCase() ? ".on" : ""), { onclick: () => onQ("category", c.name) }, c.name, h("span.n", c.products)))] : []);
  const view = h("div.seg", h("button" + (state.view === "grid" ? ".on" : ""), { title: "Cards", onclick: () => { setView("grid"); onQ(); } }, icon("grid")),
    h("button" + (state.view === "list" ? ".on" : ""), { title: "List", onclick: () => { setView("list"); onQ(); } }, icon("list")));
  return h("div.toolbar", h("div.search", icon("search"), search), status, chips, sort, view);
}

function withQ(base, q, k, v) {
  const n = new URLSearchParams(q);
  if (k) { if (v) n.set(k, v); else n.delete(k); }
  const s = n.toString();
  history.replaceState(null, "", base + (s ? "?" + s : ""));
  return n;
}

const typing = (box) => document.activeElement?.tagName === "INPUT" && box.contains(document.activeElement);

function catsOf(products) {
  const m = new Map();
  for (const p of products) if (p.category) m.set(p.category.toLowerCase(), { name: p.category, products: (m.get(p.category.toLowerCase())?.products || 0) + 1 });
  return [...m.values()].sort((a, b) => b.products - a.products);
}

// ---------------------------------------------------------------- one collection
export async function collection(main, slug, q) {
  const page = h("div.page");
  const headBox = h("div"), asksBox = h("div"), tbBox = h("div"), gridBox = h("div");
  page.append(headBox, asksBox, tbBox, gridBox);
  main.append(page);
  let cats = null;
  async function draw(k, v) {
    if (k !== undefined) q = withQ("#/c/" + slug, q, k, v);
    const params = new URLSearchParams({ q: q.get("q") || "", sort: q.get("sort") || "new", status: q.get("status") || "", category: q.get("category") || "" });
    const r = await get(`/collections/${encodeURIComponent(slug)}?${params}`);
    const c = r.collection;
    if (!cats || k === undefined) cats = catsOf((await get(`/collections/${encodeURIComponent(slug)}`)).products);
    const open = r.asks.filter((a) => a.status === "queued" || a.status === "working");
    const head = h("div.head",
      h("div.grow", h("div.crumbs", h("a", { href: "#/" }, "Shop"), " / Collection"),
        h("h1", c.emoji ? h("span.emoji", c.emoji) : null, c.name),
        c.description ? h("div.sub", c.description) : null),
      h("div.stats",
        h("div.stat", h("div.v", c.products), h("div.l", "items")),
        h("div.stat", h("div.v", money(c.basket, state.currency)), h("div.l", `basket (best prices, ${c.priced} priced)`)),
        c.budget ? h("div.stat", h("div.v" + (c.basket > c.budget ? ".bad" : ""), money(c.budget, state.currency)), h("div.l", c.basket > c.budget ? "budget · over" : "budget")) : null),
      h("div.row",
        h("button.btn.primary", { onclick: () => askModal({ collection: c.id }) }, icon("agent"), "Ask an agent"),
        h("button.btn", { onclick: () => addProduct({ collection: c.id }) }, icon("plus"), "Add"),
        h("button.iconbtn", { title: "More", onclick: (e) => menu(e.currentTarget, [
          { label: "Rename or edit", icon: "edit", fn: () => editCollection(c, draw) },
          { label: "Compare everything here", icon: "compare", fn: () => go("#/compare/new?ids=" + r.products.slice(0, 6).map((p) => p.id).join(",")), disabled: r.products.length < 2 },
          "-",
          { label: "Delete collection", icon: "trash", fn: async () => {
            if (!(await confirmBox("Delete this collection?", "Its products stay in SmartShop (under All products). You can undo this from Activity."))) return;
            await del(`/collections/${c.id}`); await loadCollections(); go("#/");
          } },
        ]) }, icon("more"))));
    headBox.replaceChildren(head);
    asksBox.replaceChildren(open.length ? h("div", { style: { marginBottom: "18px" } }, open.map((a) => askCard(a, { compact: true, onChange: () => draw() }))) : "");
    if (!tbBox.firstChild || !typing(tbBox)) tbBox.replaceChildren(toolbar(q, cats, (kk, vv) => draw(kk, vv)));
    gridBox.replaceChildren(productsView(r.products, { onChange: () => {} }));
  }
  await draw();
  return onLive(["product", "ask", "collection", "changed"], () => draw().catch(() => {}));
}

async function editCollection(c, after) {
  const name = h("input.text", { value: c.name });
  const emoji = h("input.text", { value: c.emoji, style: { width: "70px", textAlign: "center" } });
  const desc = h("input.text", { value: c.description });
  const budget = h("input.text", { type: "number", min: "0", value: c.budget ?? "" });
  modal({ title: "Edit collection", body: [h("div.row", h("label.field", h("span", "Icon"), emoji), h("label.field.grow", h("span", "Name"), name)),
    h("label.field", h("span", "Description"), desc), h("label.field", h("span", "Budget"), budget)],
  actions: [{ label: "Cancel" }, { label: "Save", cls: "primary", fn: async () => {
    const r = await patch(`/collections/${c.id}`, { name: name.value, emoji: emoji.value, description: desc.value,
      budget: budget.value ? +budget.value : null, clear_budget: !budget.value });
    await loadCollections();
    if (r.collection.slug !== c.slug) go("#/c/" + r.collection.slug); else after();
  } }] });
}

// ---------------------------------------------------------------- all products / favourites
export async function all(main, q, { favorites = false } = {}) {
  const page = h("div.page");
  main.append(page);
  const base = favorites ? "#/favorites" : "#/all";
  const headBox = h("div"), tbBox = h("div"), gridBox = h("div");
  page.append(headBox, tbBox, gridBox);
  let cats = null;
  async function draw(k, v) {
    if (k !== undefined) q = withQ(base, q, k, v);
    const params = new URLSearchParams({ q: q.get("q") || "", sort: q.get("sort") || "new", status: q.get("status") || "", category: q.get("category") || "", favorite: favorites });
    const r = await get("/products?" + params);
    if (!cats) cats = catsOf((await get("/products?favorite=" + favorites)).products);
    headBox.replaceChildren(h("div.head", h("div.grow", h("h1", favorites ? "Favourites" : "All products"), h("div.sub", `${r.products.length} product${r.products.length === 1 ? "" : "s"} across every collection`)),
      h("button.btn", { onclick: () => addProduct() }, icon("plus"), "Add product")));
    if (!tbBox.firstChild || !typing(tbBox)) tbBox.replaceChildren(toolbar(q, cats, (kk, vv) => draw(kk, vv)));
    gridBox.replaceChildren(productsView(r.products, { emptyText: favorites ? "Tap the heart on a card to keep it here." : undefined }));
  }
  await draw();
  return onLive(["product", "changed"], () => draw().catch(() => {}));
}
