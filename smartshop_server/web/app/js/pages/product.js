// One product: picture, the buy box, every store's offer with its price history, specs, notes.
import { get, post, patch, del } from "../api.js";
import { h, icon, money, pct, storeChip, ago, spark, menu, btn, fail, toast, confirmBox, promptBox, modal, debounce } from "../ui.js";
import { state, inCompare, toggleCompare, loadCollections } from "../state.js";
import { picture, collectionPicker, go } from "../components.js";
import { onLive } from "./shop.js";

const COLORS = ["#FFB02E", "#45D98E", "#8DB4FF", "#FF8FA3", "#C8A2FF", "#5ED3D3", "#F0E26A"];

function chart(offers, cur) {
  const series = offers.filter((o) => o.history?.length).map((o, i) => ({ o, color: COLORS[i % COLORS.length],
    pts: o.history.map((p) => ({ t: Date.parse(p.at), v: p.price })) }));
  if (!series.some((s) => s.pts.length > 1)) return null;
  const NS = "http://www.w3.org/2000/svg";
  const W = 640, H = 180, L = 64, R = 10, T = 10, B = 24;
  const all = series.flatMap((s) => s.pts);
  const t0 = Math.min(...all.map((p) => p.t)), t1 = Date.now();
  let lo = Math.min(...all.map((p) => p.v)), hi = Math.max(...all.map((p) => p.v));
  const pad = (hi - lo) * 0.15 || hi * 0.05; lo -= pad; hi += pad;
  const x = (t) => L + (W - L - R) * ((t - t0) / Math.max(1, t1 - t0));
  const y = (v) => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("class", "chart"); svg.setAttribute("preserveAspectRatio", "none");
  const mk = (tag, attrs, text) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); if (text) e.textContent = text; svg.append(e); return e; };
  for (let i = 0; i <= 3; i++) {
    const v = lo + (hi - lo) * i / 3, yy = y(v);
    mk("line", { x1: L, x2: W - R, y1: yy, y2: yy });
    mk("text", { x: L - 8, y: yy + 4, "text-anchor": "end" }, money(v, cur, { short: true }));
  }
  mk("text", { x: L, y: H - 6 }, new Date(t0).toLocaleDateString(undefined, { day: "numeric", month: "short" }));
  mk("text", { x: W - R, y: H - 6, "text-anchor": "end" }, "now");
  for (const s of series) {
    let d = `M${x(s.pts[0].t)},${y(s.pts[0].v)}`;
    for (let i = 1; i < s.pts.length; i++) d += `H${x(s.pts[i].t)}V${y(s.pts[i].v)}`;
    d += `H${x(t1)}`;
    mk("path", { d, class: "l", stroke: s.color });
    mk("circle", { cx: x(t1), cy: y(s.pts[s.pts.length - 1].v), r: 3.5, fill: s.color });   // today's price, even with one point
  }
  return h("div", svg, h("div.legend", series.map((s) => h("span", h("i", { style: { background: s.color } }), s.o.seller))));
}

export async function page(main, id) {
  const wrap = h("div.page");
  main.append(wrap);
  let p;
  async function draw() {
    p = (await get(`/products/${id}`)).product;
    const cur = p.best?.currency || state.currency;
    const best = p.best && p.offers.find((o) => o.id === p.best.offer);
    const priced = p.offers.filter((o) => o.price != null && o.in_stock !== false);
    const high = priced.length ? Math.max(...priced.map((o) => o.price)) : null;

    const status = h("div.seg", ["idea", "shortlist", "bought", "skip"].map((s) => h("button" + (p.status === s ? ".on" : ""), {
      onclick: async () => { await patch(`/products/${p.id}`, { status: s }).catch(fail); draw(); } },
      { idea: "Idea", shortlist: "Shortlist", bought: "Bought", skip: "Skip" }[s])));
    const fav = h("button.btn" + (p.favorite ? "" : ".ghost"), { onclick: async () => { await patch(`/products/${p.id}`, { favorite: !p.favorite }).catch(fail); draw(); } },
      icon(p.favorite ? "heartfill" : "heart"), p.favorite ? "Favourite" : "Favourite");
    const cmp = h("button.btn" + (inCompare(p.id) ? ".primary" : ""), { onclick: () => { toggleCompare(p); draw(); } }, icon("compare"), inCompare(p.id) ? "In compare" : "Compare");

    const left = h("div.pp-img",
      picture(p.image),
      h("div.coll-chips", p.collections.map((c) => h("a.chip", { href: "#/c/" + c.slug }, c.emoji ? c.emoji + " " : null, c.name)),
        h("button.chip", { onclick: editCollections }, icon("edit"), "Collections")),
      h("div.row.wrap", { style: { marginTop: "14px" } }, status),
      h("div.row.wrap", { style: { marginTop: "10px" } }, fav, cmp,
        h("button.iconbtn", { title: "More", onclick: (e) => menu(e.currentTarget, [
          { label: "Edit details", icon: "edit", fn: editDetails },
          { label: "Change picture", icon: "img", fn: changePicture },
          { label: "Check all prices now", icon: "refresh", fn: checkAll },
          "-",
          { label: "Move to trash", icon: "trash", fn: async () => {
            await del(`/products/${p.id}`);
            toast("Moved to trash", { action: { label: "Undo", fn: async () => { await post(`/products/${p.id}/restore`); go("#/p/" + p.id); } } });
            history.back();
          } },
        ]) }, icon("more"))));

    const offerRows = p.offers.map((o) => {
      const low = o.id === p.best?.offer && p.offers.length > 1;
      return h("tr" + (low ? ".low" : ""),
        h("td", h("div.seller", storeChip(o.seller), h("div", o.seller, h("small", o.domain)))),
        h("td.r", h("div.p" + (low ? ".ok" : ""), o.price != null ? money(o.price, o.currency) : "—"),
          o.mrp && o.price && o.mrp > o.price ? h("div.faint", { style: { fontSize: "12px" } }, h("s", money(o.mrp, o.currency)), " · ", pct(o.price, o.mrp) + "% off") : null,
          o.previous_price && o.price ? h("div", { class: o.price < o.previous_price ? "ok" : "bad", style: { fontSize: "12px" } },
            (o.price < o.previous_price ? "↓ " : "↑ ") + money(Math.abs(o.price - o.previous_price), o.currency)) : null),
        h("td", o.in_stock === false ? h("span.pill.bad", "Out of stock") : o.in_stock ? h("span.pill.ok", "In stock") : h("span.faint", "—"),
          o.delivery ? h("div.faint", { style: { fontSize: "12px", marginTop: "3px" } }, o.delivery) : null),
        h("td", o.history?.length > 1 ? spark(o.history, { cls: low ? "ok" : "" }) : null,
          h("div.faint", { style: { fontSize: "11.5px" }, title: o.check_error || "" }, o.checked_at ? `${ago(o.checked_at)} · ${o.checked_by}` : "no price yet",
            o.check_error ? h("span.bad", " · check failed") : null)),
        h("td.r", h("div.row", { style: { justifyContent: "flex-end", gap: "2px" } },
          h("a.btn.sm" + (low ? ".primary" : ""), { href: o.url, target: "_blank", rel: "noopener noreferrer" }, "Open", icon("ext")),
          h("button.iconbtn", { title: "More", onclick: (e) => menu(e.currentTarget, [
            { label: "Set the price", icon: "edit", fn: () => setPrice(o) },
            { label: "Check this store now", icon: "refresh", fn: () => checkOne(o) },
            { label: o.in_stock === false ? "Mark in stock" : "Mark out of stock", icon: "box", fn: async () => { await patch(`/offers/${o.id}`, { in_stock: o.in_stock === false }); draw(); } },
            "-",
            { label: "Remove this store", icon: "trash", fn: async () => { await del(`/offers/${o.id}`); draw(); } },
          ]) }, icon("more")))));
    });
    const linkIn = h("input.text", { placeholder: "Paste another store's link for this product", type: "url" });
    const addBtn = btn("Add store", async () => {
      if (!linkIn.value.trim()) return linkIn.focus();
      addBtn.disabled = true;
      try {
        const r = await post(`/products/${p.id}/offers`, { url: linkIn.value.trim(), read_link: true });
        if (r.warning) toast(r.warning + " Set the price by hand from the store's menu.", { ms: 7000 });
        linkIn.value = ""; draw();
      } catch (e) { fail(e); } finally { addBtn.disabled = false; }
    }, "", "plus");
    linkIn.addEventListener("keydown", (e) => { if (e.key === "Enter") addBtn.click(); });

    const notes = h("textarea.text", { placeholder: "Your notes: sizes, what to check, who recommended it…" }, p.notes);
    notes.value = p.notes;
    notes.addEventListener("input", debounce(() => patch(`/products/${p.id}`, { notes: notes.value }).catch(fail), 700));
    const target = h("input.text", { type: "number", min: "0", value: p.target_price ?? "", placeholder: "Tell me when it's below…", style: { width: "200px" } });
    target.addEventListener("change", async () => { await patch(`/products/${p.id}`, { target_price: target.value === "" ? "" : +target.value }).catch(fail); draw(); });

    const right = h("div",
      h("div.pp-title",
        h("div.crumbs", h("a", { href: "#/" }, "Shop"), p.collections[0] ? [" / ", h("a", { href: "#/c/" + p.collections[0].slug }, p.collections[0].name)] : null),
        h("div.muted", { style: { fontSize: "13px", textTransform: "uppercase", letterSpacing: ".06em", fontWeight: 600 } }, [p.brand, p.category].filter(Boolean).join(" · ")),
        h("h1", p.name),
        p.summary ? h("div.summary", p.summary) : null,
        p.rating ? h("div.muted", { style: { marginTop: "6px" } }, "★ " + p.rating.toFixed(1), p.rating_count ? ` · ${p.rating_count.toLocaleString()} ratings` : "") : null),
      h("div.buybox.panel",
        h("div.grow", p.best ? [h("div.big", money(p.best.price, cur)), h("div.muted", `lowest of ${p.stores} store${p.stores === 1 ? "" : "s"}, at ${p.best.seller}`,
          high && high > p.best.price ? h("span.ok", ` · ${money(high - p.best.price, cur)} less than the highest`) : null)]
          : [h("div.big.muted", "No price yet"), h("div.muted", "Add a store link or set a price.")]),
        best ? h("a.btn.primary.lg", { href: best.url, target: "_blank", rel: "noopener noreferrer" }, "Go to " + best.seller, icon("ext")) : null),
      p.why ? h("div.why", h("div.who", p.added_via === "mcp" ? icon("agent") : null, `Why ${p.added_by || "it"} picked it`), p.why) : null,
      h("h2.sec", "Where to buy", h("span.line"), h("button.btn.ghost.sm", { onclick: checkAll }, icon("refresh"), "Check prices")),
      p.offers.length ? h("div.panel", { style: { overflowX: "auto" } }, h("table.t.offers-t", h("thead", h("tr", h("th", "Store"), h("th.r", "Price"), h("th", "Stock"), h("th", "History"), h("th"))), h("tbody", offerRows)))
        : h("div.empty", "No stores yet."),
      h("div.addlink", linkIn, addBtn),
      chart(p.offers, cur) ? [h("h2.sec", "Price history", h("span.line")), h("div.panel", { style: { padding: "14px" } }, chart(p.offers, cur))] : null,
      p.specs.length ? [h("h2.sec", "Specs", h("span.line")), h("div.panel", h("table.t.spec-t", h("tbody", p.specs.map(([k, v]) => h("tr", h("td", k), h("td", v))))))] : null,
      p.pros.length || p.cons.length ? [h("h2.sec", "Pros and cons", h("span.line")), h("div.pc",
        h("div.panel", { style: { padding: "14px" } }, h("h4.ok", "Good"), h("ul", p.pros.map((x) => h("li", x)))),
        h("div.panel", { style: { padding: "14px" } }, h("h4.bad", "Watch out"), h("ul", p.cons.map((x) => h("li", x)))))] : null,
      h("h2.sec", "Your notes", h("span.line")),
      notes,
      h("div.row", { style: { marginTop: "12px" } }, h("span.muted", "Target price"), target, p.deal ? h("span.pill.ok", "It's below your target now") : null),
      p.comparisons?.length ? [h("h2.sec", "In comparisons", h("span.line")), h("div.row.wrap", p.comparisons.map((c) => h("a.chip", { href: "#/compare/" + c.id }, icon("compare"), c.name)))] : null,
      h("div.faint", { style: { fontSize: "12.5px", marginTop: "28px" } }, `Added by ${p.added_by || "someone"} (${p.added_via}) ${ago(p.created_at)}`,
        p.ask ? [" for ", h("a", { href: "#/asks" }, "“" + p.ask.prompt + "”")] : null));
    wrap.replaceChildren(h("div.pp-grid", left, right));
  }

  async function setPrice(o) {
    const v = await promptBox(`Price at ${o.seller}`, "Price you see on the store page now", o.price ?? "");
    if (v === null || v === "") return;
    try { await patch(`/offers/${o.id}`, { price: +v }); draw(); } catch (e) { fail(e); }
  }
  async function checkOne(o) {
    toast(`Reading ${o.seller}…`, { ms: 1800 });
    try { const r = await post(`/offers/${o.id}/check`); toast(r.ok ? `${o.seller}: ${money(r.price, o.currency)}` : `${o.seller}: ${r.error}`, { bad: !r.ok, ms: 6000 }); draw(); } catch (e) { fail(e); }
  }
  async function checkAll() {
    toast("Reading every store page…", { ms: 2000 });
    try {
      const r = await post(`/products/${p.id}/check`);
      toast(`${r.ok} of ${r.checked} stores answered with a price.` + (r.errors.length ? " Some stores refuse automated reads; agents or you can set those." : ""), { ms: 6500 });
      draw();
    } catch (e) { fail(e); }
  }
  function editCollections() {
    const pick = collectionPicker(p.collections.map((c) => c.id));
    modal({ title: "Collections", body: [h("p.muted", { style: { marginTop: 0 } }, "A product can sit in several collections."), pick.el], actions: [{ label: "Cancel" }, { label: "Save", cls: "primary", fn: async () => {
      const want = new Set(pick.value()), have = new Set(p.collections.map((c) => c.id));
      for (const c of want) if (!have.has(c)) await post(`/products/${p.id}/collections`, { collection: c, on: true });
      for (const c of have) if (!want.has(c)) await post(`/products/${p.id}/collections`, { collection: c, on: false });
      await loadCollections(); draw();
    } }] });
  }
  function editDetails() {
    const f = (v, ph) => h("input.text", { value: v || "", placeholder: ph || "" });
    const name = f(p.name), brand = f(p.brand), category = f(p.category), summary = f(p.summary);
    const specs = h("textarea.text", { placeholder: "One per line: Capacity: 1 TB" }, p.specs.map(([k, v]) => `${k}: ${v}`).join("\n"));
    specs.value = p.specs.map(([k, v]) => `${k}: ${v}`).join("\n");
    const pros = h("textarea.text", { style: { minHeight: "60px" } }); pros.value = p.pros.join("\n");
    const cons = h("textarea.text", { style: { minHeight: "60px" } }); cons.value = p.cons.join("\n");
    modal({ title: "Edit details", wide: true, body: [
      h("label.field", h("span", "Name"), name),
      h("div.row", h("label.field.grow", h("span", "Brand"), brand), h("label.field.grow", h("span", "Category"), category)),
      h("label.field", h("span", "Summary"), summary),
      h("label.field", h("span", "Specs"), specs),
      h("div.row", h("label.field.grow", h("span", "Pros (one per line)"), pros), h("label.field.grow", h("span", "Cons (one per line)"), cons))],
    actions: [{ label: "Cancel" }, { label: "Save", cls: "primary", fn: async () => {
      await patch(`/products/${p.id}`, { name: name.value, brand: brand.value, category: category.value, summary: summary.value,
        specs: specs.value.split("\n").filter((l) => l.includes(":")).map((l) => [l.slice(0, l.indexOf(":")).trim(), l.slice(l.indexOf(":") + 1).trim()]),
        pros: pros.value.split("\n").filter(Boolean), cons: cons.value.split("\n").filter(Boolean) });
      draw();
    } }] });
  }
  function changePicture() {
    const url = h("input.text", { type: "url", placeholder: "https://… direct link to a picture" });
    const file = h("input", { type: "file", accept: "image/png,image/jpeg,image/webp" });
    modal({ title: "Change picture", body: [h("label.field", h("span", "From a link"), url), h("label.field", h("span", "Or upload"), file)],
      actions: [{ label: "Cancel" }, { label: "Save", cls: "primary", fn: async () => {
        let body = { image_url: url.value.trim() };
        if (file.files[0]) body = { image_base64: await new Promise((res) => { const r = new FileReader(); r.onload = () => res(r.result); r.readAsDataURL(file.files[0]); }) };
        await post(`/products/${p.id}/picture`, body); draw();
      } }] });
  }
  await draw();
  return onLive(["product"], (e) => { if (e.id === +id) draw().catch(() => {}); });
}
