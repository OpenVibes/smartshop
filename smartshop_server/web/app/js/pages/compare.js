// Comparisons: the saved list, and the side-by-side table (where to buy, price, rating, specs, pros/cons, verdict).
import { get, post, patch, del } from "../api.js";
import { h, icon, money, storeChip, ago, btn, fail, toast, promptBox, confirmBox } from "../ui.js";
import { state, clearCompare, toggleCompare } from "../state.js";
import { picture, go } from "../components.js";
import { onLive } from "./shop.js";

export async function list(main) {
  const page = h("div.page");
  main.append(page);
  async function draw() {
    const r = await get("/comparisons");
    page.replaceChildren(
      h("div.head", h("div.grow", h("h1", "Comparisons"), h("div.sub", "Pick 2–6 products with the compare button on any card, then compare them side by side. Agents save comparisons too."))),
      state.compare.length >= 2 ? h("div.panel.row", { style: { padding: "12px 14px", marginBottom: "18px" } }, icon("compare"), h("span.grow", `${state.compare.length} products picked`),
        h("a.btn.primary", { href: "#/compare/new?ids=" + state.compare.map((c) => c.id).join(",") }, "Compare them")) : null,
      r.comparisons.length ? h("div.cgrid.stagger", r.comparisons.map((c, i) => h("a.ccard", { href: "#/compare/" + c.id, style: { "--i": i } },
        h("div.mosaic.n" + Math.max(1, Math.min(4, c.images.length)), c.images.length ? c.images.map((src) => h("div", h("img", { src, alt: "" }))) : [h("div", h("div.none", icon("compare")))]),
        h("div.body", h("h3", h("span.ellipsis", c.name)),
          h("div.meta", `${c.products.length} products`, c.collection ? h("span", "· " + c.collection.name) : null, c.verdict ? h("span.pill.acc", "verdict") : null, h("span", "· " + ago(c.updated_at)))))))
        : h("div.empty", h("b", "No saved comparisons"), "Tick the compare button on two or more cards to start one."));
  }
  await draw();
  return onLive(["comparison", "changed"], () => draw().catch(() => {}));
}

export async function view(main, id, q) {
  const page = h("div.page");
  main.append(page);
  const adhoc = id === "new";
  let onlyDiff = false;

  async function draw() {
    let cmp = null, v;
    if (adhoc) {
      const ids = (q.get("ids") || "").split(",").map(Number).filter(Boolean);
      if (ids.length < 2) { page.replaceChildren(h("div.empty", h("b", "Pick at least two products"), "Use the compare button on product cards.")); return; }
      v = (await post("/compare", { products: ids })).view;
    } else {
      cmp = (await get(`/comparisons/${id}`)).comparison;
      v = cmp.view;
    }
    const items = v.items, cur = state.currency;
    const ids = items.map((p) => p.id);
    const rated = items.map((p) => p.rating || 0), bestRating = Math.max(...rated);

    const head = h("tr", h("th", ""), items.map((p) => h("th.cmp-head",
      h("a", { href: "#/p/" + p.id }, picture(p.image)),
      h("a.nm", { href: "#/p/" + p.id }, p.name),
      h("div.muted", { style: { fontSize: "12px", fontWeight: 400, marginTop: "3px" } }, [p.brand, p.category].filter(Boolean).join(" · ")),
      h("button.btn.ghost.sm", { style: { marginTop: "6px", marginLeft: "-8px" }, onclick: () => remove(p.id) }, icon("x"), "Remove"))));
    const row = (label, cells, cls = "") => h("tr" + cls, h("td", label), cells);
    const sect = (label) => h("tr.sect", h("td", label), items.map(() => h("td")));

    const sellers = v.sellers;
    const body = [
      sect("Price"),
      row("Best price", items.map((p) => h("td" + (p.best && p.best.price === v.cheapest && items.length > 1 ? ".win" : ""),
        p.best ? [h("div.cmp-price", { class: p.best.price === v.cheapest ? "ok" : "" }, money(p.best.price, p.best.currency)), h("div.muted", { style: { fontSize: "12px" } }, "at " + p.best.seller)] : h("span.faint", "no price")))),
      row("Compared to cheapest", items.map((p) => h("td", p.best && v.cheapest != null ? (p.best.price === v.cheapest ? h("span.ok", "Cheapest") : h("span.muted", "+" + money(p.best.price - v.cheapest, cur))) : "—"))),
      sect("Where to buy"),
      ...sellers.map((s) => row(h("span.row", storeChip(s), s), items.map((p) => {
        const o = p.offers.find((x) => x.seller === s);
        if (!o) return h("td.faint", "—");
        const low = o.id === p.best?.offer;
        return h("td", h("a", { href: o.url, target: "_blank", rel: "noopener noreferrer", style: { textDecoration: "none", fontWeight: 650 }, class: low ? "ok" : "" },
          o.price != null ? money(o.price, o.currency) : "see store", " ", icon("ext")),
          o.in_stock === false ? h("div.bad", { style: { fontSize: "12px" } }, "out of stock") : null);
      }))),
      sect("Reviews"),
      row("Rating", items.map((p) => h("td" + (p.rating && p.rating === bestRating && items.length > 1 ? ".win" : ""), p.rating ? `★ ${p.rating.toFixed(1)}` + (p.rating_count ? ` (${p.rating_count.toLocaleString()})` : "") : h("span.faint", "—")))),
      v.specs.length ? sect("Specs") : null,
      ...v.specs.filter((s) => !onlyDiff || s.differs).map((s) => row(s.key, s.values.map((x) => h("td", x || h("span.faint", "—"))), s.differs ? "" : ".same")),
      sect("Good and bad"),
      row("Pros", items.map((p) => h("td", p.pros.length ? h("ul", { style: { margin: 0, paddingLeft: "16px" } }, p.pros.map((x) => h("li", x))) : h("span.faint", "—")))),
      row("Cons", items.map((p) => h("td", p.cons.length ? h("ul", { style: { margin: 0, paddingLeft: "16px" } }, p.cons.map((x) => h("li", x))) : h("span.faint", "—")))),
      row("Why it's here", items.map((p) => h("td.muted", { style: { fontSize: "13px" } }, p.why || "—"))),
    ];

    const verdictBox = h("div.verdict.panel",
      h("div.row", { style: { marginBottom: "8px" } }, h("b.grow", "Verdict"),
        cmp ? btn(cmp.verdict ? "Ask the local model again" : "Ask the local model", aiVerdict, "sm", "agent") : null,
        cmp ? btn("Write it", writeVerdict, "sm ghost", "edit") : null),
      cmp?.verdict ? [h("div.txt", cmp.verdict), h("div.by", `${cmp.verdict_by} · ${ago(cmp.verdict_at)}`)]
        : h("div.muted", adhoc ? "Save this comparison to get a verdict from the server's own model or from an agent." : "No verdict yet. The local model reads only these cards, never the web, so it can't invent prices."));
    async function aiVerdict(e) {
      const b = e.currentTarget; b.disabled = true;
      verdictBox.querySelector(".txt, .muted")?.replaceWith(h("div.muted", "Thinking on the server's GPU…"));
      try { await post(`/comparisons/${id}/verdict`); await draw(); } catch (x) { fail(x); b.disabled = false; draw(); }
    }
    async function writeVerdict() {
      const t = await promptBox("Verdict", "Which one to buy, and why", cmp.verdict || "");
      if (t === null) return;
      await patch(`/comparisons/${id}`, { verdict: t }).catch(fail); draw();
    }

    page.replaceChildren(
      h("div.head", h("div.grow", h("div.crumbs", h("a", { href: "#/compare" }, "Comparisons"), " / ", adhoc ? "New" : "Saved"),
        h("h1", cmp ? cmp.name : `Comparing ${items.length} products`),
        cmp?.collection ? h("div.sub", h("a", { href: "#/c/" + cmp.collection.slug }, cmp.collection.name)) : null),
        h("label.row", { style: { cursor: "pointer", fontSize: "13px" } }, h("input", { type: "checkbox", checked: onlyDiff, onchange: (e) => { onlyDiff = e.target.checked; draw(); } }), "Only differences"),
        adhoc ? h("button.btn.primary", { onclick: save }, icon("check"), "Save comparison") : h("button.iconbtn", { title: "Delete", onclick: trash }, icon("trash")),
        adhoc ? null : btn("Rename", rename, "ghost")),
      verdictBox,
      h("div.cmp-wrap", h("table.cmp", h("thead", head), h("tbody", body))));

    async function save() {
      const name = await promptBox("Save comparison", "Name", items.map((p) => p.name.split(" ").slice(0, 2).join(" ")).join(" vs ").slice(0, 80));
      if (name === null) return;
      const col = items[0].collections[0]?.id;
      const r = await post("/comparisons", { products: ids, name, collection: col ?? null });
      clearCompare();
      go("#/compare/" + r.comparison.id);
    }
    async function rename() {
      const n = await promptBox("Rename", "Name", cmp.name);
      if (n) { await patch(`/comparisons/${id}`, { name: n }).catch(fail); draw(); }
    }
    async function trash() {
      if (!(await confirmBox("Delete this comparison?", "The products stay. You can undo it from Activity."))) return;
      await del(`/comparisons/${id}`); go("#/compare");
    }
    async function remove(pid) {
      const left = ids.filter((x) => x !== pid);
      if (left.length < 2) return toast("A comparison needs at least two products.");
      if (adhoc) { const c = state.compare.find((x) => x.id === pid); if (c) toggleCompare(c); history.replaceState(null, "", "#/compare/new?ids=" + left.join(",")); q.set("ids", left.join(",")); }
      else await patch(`/comparisons/${id}`, { products: left }).catch(fail);
      draw();
    }
  }
  await draw();
  return onLive(["product", "comparison"], () => draw().catch(() => {}));
}
