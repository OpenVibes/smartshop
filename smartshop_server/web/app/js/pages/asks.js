// Asks: requests for agents. Write one, watch agents pick it up, post progress and add cards, live.
import { get } from "../api.js";
import { h, icon } from "../ui.js";
import { askCard, askComposer } from "../components.js";
import { onLive } from "./shop.js";

export async function page(main, q) {
  const wrap = h("div.page.narrow");
  main.append(wrap);
  let filter = q.get("status") || "";
  const runnersBox = h("div"), listBox = h("div"), segBox = h("div", { style: { marginBottom: "14px" } });
  wrap.append(
    h("div.head", h("div.grow", h("h1", "Ask an agent"), h("div.sub", "Write what you need. An agent on one of your machines picks it up, searches stores, and puts cards with prices and links into your collection while you do something else."))),
    askComposer({ onSent: () => draw() }), runnersBox, segBox, listBox);

  async function draw() {
    const r = await get("/asks?limit=100" + (filter ? "&status=" + filter : ""));
    const on = r.runners.filter((x) => x.online);
    runnersBox.replaceChildren(h("div.runners",
      on.length ? [h("span.ok", h("span.dot.live")), ...on.map((x) => h("span.r", h("b", x.name), x.agents.length ? " · " + x.agents.join(", ") : "")), h("span", "listening")]
        : [h("span.faint", h("span.dot")), h("span", "No runner online. Asks wait in the queue; any agent connected to SmartShop's MCP can also take them with next_ask."), h("a", { href: "#/settings/agents" }, "Set one up")]));
    segBox.replaceChildren(h("div.seg", [["", "All"], ["open", "Open"], ["done", "Done"], ["failed", "Failed"]].map(([v, l]) =>
      h("button" + (filter === v ? ".on" : ""), { onclick: () => { filter = v; draw(); } }, l))));
    if (!r.asks.length) { listBox.replaceChildren(h("div.empty", h("b", "Nothing asked yet"), "Try one of the ideas above.")); return; }
    const full = await Promise.all(r.asks.slice(0, 30).map((a) => get(`/asks/${a.id}`).then((x) => x.ask).catch(() => a)));
    listBox.replaceChildren(h("div.stagger", full.map((a, i) => { const c = askCard(a, { onChange: draw }); c.style.setProperty("--i", i); return c; })));
  }
  await draw();
  return onLive(["ask", "product"], () => draw().catch(() => {}));
}
