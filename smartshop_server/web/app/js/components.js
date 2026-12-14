// Pieces used on several pages: product cards and rows, collection cards, ask cards, the compare tray,
// and the add-product and ask dialogs.
import { get, post, patch } from "./api.js";
import { h, icon, money, pct, storeChip, ago, toast, fail, modal, btn, clear } from "./ui.js";
import { state, inCompare, toggleCompare, clearCompare, onChange, loadCollections } from "./state.js";

export const go = (hash) => { location.hash = hash; };
const cur = (p) => p?.best?.currency || state.currency;

export function picture(src, cls = "") {
  return h("div.shelf" + (cls ? "." + cls : ""), src ? h("img", { src, alt: "", loading: "lazy" }) : h("div.none", icon("box")));
}

function badges(p) {
  const b = [];
  if (p.status === "bought") b.push(h("span.badge.bought", "Bought"));
  else if (p.status === "shortlist") b.push(h("span.badge", "Shortlist"));
  else if (p.status === "skip") b.push(h("span.badge", "Skipped"));
  if (p.deal) b.push(h("span.badge.deal", "Below target"));
  const best = p.best && p.offers.find((o) => o.id === p.best.offer);
  if (best?.previous_price && best.previous_price > best.price) b.push(h("span.badge.drop", "↓ " + money(best.previous_price - best.price, cur(p))));
  return b;
}

function favButton(p, onDone) {
  const b = h("button.tick.fav" + (p.favorite ? ".on" : ""), { title: p.favorite ? "Remove from favourites" : "Favourite", type: "button",
    onclick: async (e) => {
      e.stopPropagation();
      p.favorite = !p.favorite;
      b.classList.toggle("on", p.favorite); b.replaceChildren(icon(p.favorite ? "heartfill" : "heart"));
      try { await patch(`/products/${p.id}`, { favorite: p.favorite }); onDone?.(); } catch (x) { fail(x); }
    } }, icon(p.favorite ? "heartfill" : "heart"));
  return b;
}

function compareButton(p, card) {
  const on = inCompare(p.id);
  const b = h("button.tick" + (on ? ".on" : ""), { title: "Compare", type: "button", onclick: (e) => {
    e.stopPropagation(); toggleCompare(p);
    const now = inCompare(p.id);
    b.classList.toggle("on", now); card?.classList.toggle("sel", now);
  } }, icon("compare"));
  return b;
}

export function priceBlock(p, { at = true } = {}) {
  if (!p.best) return h("div.price", h("span.big.muted", "No price yet"));
  const best = p.offers.find((o) => o.id === p.best.offer);
  const mrp = best?.mrp && best.mrp > p.best.price ? best.mrp : null;
  return h("div.price",
    h("span.big", money(p.best.price, cur(p))),
    mrp ? h("span.mrp", money(mrp, cur(p))) : null,
    mrp ? h("span.off", pct(p.best.price, mrp) + "% off") : null,
    at ? h("span.at", "at " + p.best.seller) : null);
}

export function saving(p) {
  const priced = p.offers.filter((o) => o.price != null && o.in_stock !== false);
  if (priced.length < 2) return null;
  const top = priced[priced.length - 1];
  return h("div.save", `${money(top.price - p.best.price, cur(p))} less than ${top.seller}`);
}

export function productCard(p, { i = 0, onChange: changed } = {}) {
  const fresh = state.seen.size && !state.seen.has(p.id);
  state.seen.add(p.id);
  const card = h("article.pcard" + (inCompare(p.id) ? ".sel" : "") + (p.status === "skip" ? ".skip" : "") + (fresh ? ".arrive" : ""),
    { style: { "--i": i }, onclick: () => go("#/p/" + p.id), tabindex: 0, onkeydown: (e) => { if (e.key === "Enter") go("#/p/" + p.id); } });
  const shelf = picture(p.image);
  shelf.append(h("div.tl"), h("div.tr"), h("div.bl", badges(p)));
  shelf.querySelector(".tl").append(compareButton(p, card));
  shelf.querySelector(".tr").append(favButton(p, changed));
  const lowId = p.best?.offer;
  card.append(shelf, h("div.body",
    h("div.kicker.ellipsis", [p.brand, p.category].filter(Boolean).join(" · ") || " "),
    h("h3.clamp2", { title: p.name }, p.name),
    priceBlock(p),
    saving(p),
    p.offers.length ? h("div.offers-mini", p.offers.slice(0, 3).map((o) => h("a.om" + (o.id === lowId && p.offers.length > 1 ? ".low" : "") + (o.in_stock === false ? ".oos" : ""),
      { href: o.url, target: "_blank", rel: "noopener noreferrer", onclick: (e) => e.stopPropagation(), title: `Open at ${o.seller}` },
      storeChip(o.seller), h("span.ellipsis", o.seller), h("span.p", o.price != null ? money(o.price, o.currency) : "—"), icon("ext", "ext"))),
      p.offers.length > 3 ? h("div.faint", { style: { fontSize: "12px", paddingTop: "3px" } }, `+${p.offers.length - 3} more stores`) : null) : null,
    h("div.foot", p.added_via === "mcp" ? icon("agent") : null, h("span.ellipsis", `${p.added_by || "Someone"} · ${ago(p.created_at)}`))));
  return card;
}

export function productRow(p) {
  const fresh = state.seen.size && !state.seen.has(p.id);
  state.seen.add(p.id);
  const check = h("button.box-check" + (inCompare(p.id) ? ".on" : ""), { title: "Compare", onclick: (e) => {
    e.stopPropagation(); toggleCompare(p); check.classList.toggle("on", inCompare(p.id));
  } }, icon("check"));
  return h("div.prow" + (fresh ? ".arrive" : ""), { onclick: () => go("#/p/" + p.id) },
    check,
    h("div.thumb", p.image ? h("img", { src: p.image, alt: "", loading: "lazy" }) : icon("box")),
    h("div", { style: { minWidth: 0 } }, h("div.nm.ellipsis", p.name), h("div.faint.ellipsis", { style: { fontSize: "12.5px" } }, [p.brand, p.category, p.status !== "idea" ? p.status : ""].filter(Boolean).join(" · "))),
    h("div.hide-s.row", { style: { gap: "4px" } }, p.offers.slice(0, 5).map((o) => storeChip(o.seller)), h("span.faint", { style: { fontSize: "12.5px", marginLeft: "4px" } }, `${p.stores} store${p.stores === 1 ? "" : "s"}`)),
    h("div.hide-s.muted", { style: { fontSize: "13px" } }, p.best ? "at " + p.best.seller : "", p.spread ? h("div.ok", { style: { fontSize: "12px" } }, "spread " + money(p.spread, cur(p))) : null),
    h("div.pp", p.best ? money(p.best.price, cur(p)) : h("span.faint", "—")));
}

export function productsView(list, { emptyText, onChange: changed } = {}) {
  if (!list.length) return h("div.empty", h("b", "No products here yet"), emptyText || "Add one from a store link, or ask an agent to find some.");
  if (state.view === "list") return h("div.plist.stagger", list.map((p) => productRow(p)));
  return h("div.pgrid.stagger", list.map((p, i) => productCard(p, { i: Math.min(i, 16), onChange: changed })));
}

export function collectionCard(c, i = 0) {
  const covers = c.covers.slice(0, 4);
  const over = c.budget && c.basket > c.budget;
  return h("a.ccard", { href: "#/c/" + c.slug, style: { "--i": i } },
    h("div.mosaic.n" + Math.max(1, covers.length), covers.length ? covers.map((src) => h("div", h("img", { src, alt: "", loading: "lazy" })))
      : [h("div", h("div.none", c.emoji || icon("cart")))]),
    h("div.body",
      h("h3", c.emoji ? h("span", c.emoji) : null, h("span.ellipsis", c.name)),
      h("div.meta", h("span", `${c.products} item${c.products === 1 ? "" : "s"}`), c.basket ? h("span", "· " + money(c.basket, state.currency) + " basket") : null,
        c.asks_working ? h("span.pill.acc", h("span.dot.live"), "agent working") : c.asks_waiting ? h("span.pill", "ask waiting") : null),
      c.budget ? h("div.budget", h("div.bar" + (over ? ".over" : ""), h("i", { style: { width: Math.min(100, (c.basket / c.budget) * 100) + "%" } })),
        h("div.t", h("span", over ? `${money(c.basket - c.budget, state.currency)} over budget` : `${money(c.budget - c.basket, state.currency)} left`), h("span", "of " + money(c.budget, state.currency)))) : null));
}

export function statusPill(s) {
  const label = { queued: "Waiting", working: "Working", done: "Done", failed: "Failed", cancelled: "Cancelled" }[s] || s;
  return h("span.pill.status." + s, s === "working" ? h("span.dot.live") : h("span.dot"), label);
}

export function askCard(a, { compact = false, onChange: changed } = {}) {
  const notes = compact ? a.notes.slice(-2) : a.notes;
  const acts = [];
  if (a.status === "queued" || a.status === "working") acts.push(btn("Cancel", async () => { try { await post(`/asks/${a.id}/cancel`); changed?.(); } catch (e) { fail(e); } }, "sm ghost"));
  else if (!compact) acts.push(btn("Ask again", async () => { try { await post(`/asks/${a.id}/retry`); changed?.(); } catch (e) { fail(e); } }, "sm ghost", "refresh"));
  return h("div.ask.panel", { id: "ask-" + a.id },
    h("div.top", h("div.grow",
      h("div.prompt" + (compact ? ".clamp2" : ""), a.prompt),
      h("div.meta", statusPill(a.status),
        a.collection ? h("a", { href: "#/c/" + a.collection.slug }, (a.collection.emoji ? a.collection.emoji + " " : "") + a.collection.name) : null,
        a.budget ? h("span", "≤ " + money(a.budget, state.currency) + " each") : null,
        a.agent ? h("span", "for " + a.agent) : null,
        a.worker ? h("span", icon("agent"), " ", a.worker) : null,
        h("span", ago(a.finished_at || a.started_at || a.created_at)),
        a.products ? h("span.acc", `${a.products} card${a.products === 1 ? "" : "s"}`) : null)),
      acts),
    notes.length ? h("div.notes", notes.map((n) => h("div.n", h("time", new Date(n.at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })), n.text))) : null,
    a.summary && !compact ? h("div.summary", a.summary) : null,
    a.items?.length ? h("div.items", a.items.map((p) => h("a", { href: "#/p/" + p.id }, picture(p.image), h("div.t.ellipsis", p.name), h("div.p", p.best ? money(p.best.price, cur(p)) : "—")))) : null);
}

// ---------------------------------------------------------------- compare tray
let trayEl = null;
export function mountTray() {
  const draw = () => {
    trayEl?.remove(); trayEl = null;
    if (!state.compare.length || location.hash.startsWith("#/compare/new")) return;
    trayEl = h("div.tray",
      h("div.thumbs", state.compare.map((c) => h("div", { title: c.name }, c.image ? h("img", { src: c.image, alt: "" }) : icon("box"),
        h("button", { title: "Remove", onclick: () => toggleCompare(c) }, icon("x"))))),
      h("span.label", state.compare.length === 1 ? "Pick one more to compare" : `${state.compare.length} picked`),
      btn("Clear", clearCompare, "ghost sm"),
      h("button.btn.primary", { disabled: state.compare.length < 2, onclick: () => go("#/compare/new?ids=" + state.compare.map((c) => c.id).join(",")) }, icon("compare"), "Compare"));
    document.body.append(trayEl);
  };
  onChange((w) => { if (w === "compare") draw(); });
  window.addEventListener("hashchange", draw);
  draw();
}

// ---------------------------------------------------------------- pickers
export function collectionPicker(selected = []) {
  const chosen = new Set(selected.map(String));
  const wrap = h("div.collpick");
  const draw = () => wrap.replaceChildren(...state.collections.map((c) => h("button.chip" + (chosen.has(String(c.id)) ? ".on" : ""), { type: "button",
    onclick: () => { chosen.has(String(c.id)) ? chosen.delete(String(c.id)) : chosen.add(String(c.id)); draw(); } }, c.emoji ? c.emoji + " " : null, c.name)),
    h("button.chip", { type: "button", onclick: async () => {
      const name = prompt("New collection name");
      if (!name) return;
      try { const r = await post("/collections", { name }); await loadCollections(); chosen.add(String(r.collection.id)); draw(); } catch (e) { fail(e); }
    } }, icon("plus"), "New"));
  draw();
  return { el: wrap, value: () => [...chosen].map(Number) };
}

// ---------------------------------------------------------------- add a product
export function addProduct({ collection } = {}) {
  let mode = "link", preview = null;
  const url = h("input.text", { placeholder: "https://… a product page at any store", type: "url" });
  const pv = h("div");
  const picker = collectionPicker(collection ? [collection] : []);
  const name = h("input.text", { placeholder: "Exact model and variant" });
  const brand = h("input.text", { placeholder: "Brand" });
  const category = h("input.text", { placeholder: "Category" });
  const offerUrl = h("input.text", { placeholder: "Store link (optional)", type: "url" });
  const price = h("input.text", { placeholder: "Price", type: "number", min: "0", step: "1" });
  const image = h("input.text", { placeholder: "Picture link (optional)", type: "url" });
  const why = h("textarea.text", { placeholder: "Notes: why you want it, what to check…", style: { minHeight: "60px" } });
  const read = btn("Read page", async () => {
    if (!url.value.trim()) return;
    read.disabled = true; clear(pv).append(h("div.muted", { style: { padding: "10px 0" } }, "Reading the store page…"));
    try {
      preview = (await post("/links/preview", { url: url.value.trim() })).link;
      clear(pv).append(h("div.preview.panel",
        h("div.shelf", h("div.none", icon(preview.image_url ? "img" : "box"))),
        h("div", h("div.kicker.muted", { style: { fontSize: "12px" } }, preview.seller + (preview.brand ? " · " + preview.brand : "")),
          h("div", { style: { fontWeight: 620, margin: "3px 0 6px" } }, preview.name || "(no name on the page)"),
          h("div.price", h("span.big", { style: { fontSize: "19px" } }, preview.price ? money(preview.price, preview.currency || state.currency) : "No price on the page"),
            preview.in_stock === 0 ? h("span.pill.bad", "Out of stock") : null),
          h("div.hint", { style: { marginTop: "6px" } }, preview.image_url ? "Picture found: SmartShop keeps a copy." : "No picture on the page."),
          preview.existing ? h("div.hint", { style: { marginTop: "6px" } }, `Already on SmartShop as “${preview.existing.name}”; this store will be added to it.`) : null)));
    } catch (e) { clear(pv).append(h("div.err", e.message + " You can still add it by hand.")); preview = null; }
    finally { read.disabled = false; }
  });
  url.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); read.click(); } });
  const linkPane = h("div", h("label.field", h("span", "Store link"), h("div.row", url, read)), pv);
  const handPane = h("div.hidden",
    h("label.field", h("span", "Name"), name),
    h("div.row", h("label.field.grow", h("span", "Brand"), brand), h("label.field.grow", h("span", "Category"), category)),
    h("div.row", h("label.field.grow", h("span", "Store link"), offerUrl), h("label.field", { style: { width: "130px" } }, h("span", "Price"), price)),
    h("label.field", h("span", "Picture"), image),
    h("label.field", h("span", "Notes"), why));
  const seg = h("div.seg", { style: { marginBottom: "14px" } },
    h("button.on", { type: "button", onclick: (e) => setMode("link", e.target) }, icon("link"), "From a link"),
    h("button", { type: "button", onclick: (e) => setMode("hand", e.target) }, icon("edit"), "By hand"));
  function setMode(m, b) {
    mode = m; seg.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b.closest("button")));
    linkPane.classList.toggle("hidden", m !== "link"); handPane.classList.toggle("hidden", m !== "hand");
  }
  modal({ title: "Add a product", wide: true, body: [seg, linkPane, handPane, h("label.field", h("span", "Collections"), picker.el)], actions: [
    { label: "Cancel" },
    { label: "Add to SmartShop", cls: "primary", fn: async () => {
      let body;
      if (mode === "link") {
        if (!url.value.trim()) throw new Error("Paste a store link first.");
        body = { name: preview?.name || "", offers: [{ url: url.value.trim() }], read_links: true, collections: picker.value() };
      } else {
        if (!name.value.trim()) throw new Error("Give it a name.");
        body = { name: name.value.trim(), brand: brand.value.trim(), category: category.value.trim(), notes: why.value.trim(),
          image_url: image.value.trim(), collections: picker.value(),
          offers: offerUrl.value.trim() ? [{ url: offerUrl.value.trim(), price: price.value ? +price.value : null }] : [], read_links: !price.value && !!offerUrl.value.trim() };
      }
      const r = await post("/products", body);
      (r.warnings || []).forEach((w) => toast(w, { ms: 6000 }));
      toast(r.merged ? "Added the store to an existing card" : "Added to SmartShop", { action: { label: "Open", fn: () => go("#/p/" + r.product.id) } });
      loadCollections().catch(() => {});
    } },
  ] });
  setTimeout(() => url.focus(), 30);
}

// ---------------------------------------------------------------- ask an agent
export const IDEAS = [
  "I'm turning my laptop into a home server. Find useful accessories and add links from two stores each.",
  "Compare the best 1 TB NVMe SSDs under ₹7,000 and tell me which to buy.",
  "Find a quiet UPS that can signal my server to shut down.",
  "Find a USB-C dock that can drive a 27-inch monitor and charge a laptop at 65 W.",
];

export function askComposer({ collection, onSent, compact = false } = {}) {
  const ta = h("textarea.text", { placeholder: "What should an agent find for you? e.g. “I'm building a server with my laptop. Find useful accessories and push them to my collection.”" });
  const sel = h("select.text", h("option", { value: "" }, "No collection"),
    state.collections.map((c) => h("option", { value: c.id, selected: String(c.id) === String(collection ?? "") }, (c.emoji ? c.emoji + " " : "") + c.name)),
    h("option", { value: "__new" }, "New collection…"));
  const budget = h("input.text", { type: "number", min: "0", step: "100", placeholder: "Max per item", style: { width: "140px" } });
  const agent = h("select.text", h("option", { value: "" }, "Any agent"), h("option", { value: "claude" }, "Claude Code"), h("option", { value: "codex" }, "Codex"));
  const send = h("button.btn.primary", { type: "button", onclick: submit }, icon("agent"), "Send to an agent");
  async function submit() {
    const text = ta.value.trim();
    if (text.length < 4) { ta.focus(); return; }
    let col = sel.value || null;
    if (col === "__new") { col = prompt("Name for the new collection"); if (!col) return; }
    send.disabled = true;
    try {
      const r = await post("/asks", { prompt: text, collection: col, budget: budget.value ? +budget.value : null, agent: agent.value });
      ta.value = ""; budget.value = "";
      toast("Queued. An agent will pick it up and cards will appear as it works.");
      loadCollections().catch(() => {});
      onSent?.(r.ask);
    } catch (e) { fail(e); } finally { send.disabled = false; }
  }
  ta.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit(); });
  return h("div.composer.panel", ta,
    compact ? null : h("div.ideas", IDEAS.map((t) => h("button.chip", { type: "button", onclick: () => { ta.value = t; ta.focus(); } }, t.length > 58 ? t.slice(0, 56) + "…" : t))),
    h("div.opts", sel, budget, agent, h("span.grow"), h("span.faint", { style: { fontSize: "12px" } }, "⌘↵"), send));
}

export function askModal(opts = {}) {
  const m = modal({ title: "Ask an agent", wide: true, body: [
    h("p.muted", { style: { marginTop: 0 } }, "Agents work on it in the background: they search stores, add cards with prices and links, and post progress here."),
    askComposer({ ...opts, onSent: () => { m.close(); go("#/asks"); } })] });
}

export async function refreshCurrency() {
  try { const o = await get("/overview"); state.currency = o.currency || "INR"; } catch {}
}
