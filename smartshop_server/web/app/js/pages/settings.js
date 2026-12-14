// Settings: account, AI access (API keys + how to connect agents and the runner), activity log.
import { get, post, patch, del } from "../api.js";
import { h, icon, ago, btn, fail, toast, copy, confirmBox, money } from "../ui.js";
import { state } from "../state.js";
import { go } from "../components.js";
import { onLive } from "./shop.js";

const ACTIONS = {
  "product.add": "added", "product.merge": "added stores to", "product.update": "edited", "product.trash": "trashed",
  "product.restore": "restored", "product.picture": "changed the picture of", "product.collect": "collected",
  "product.uncollect": "took out", "offer.add": "added a store:", "offer.price": "updated a price:", "offer.remove": "removed a store:",
  "collection.create": "created the collection", "collection.update": "edited the collection", "collection.trash": "deleted the collection",
  "comparison.create": "saved the comparison", "comparison.update": "updated the comparison", "comparison.trash": "deleted the comparison",
  "ask.create": "asked", "ask.claim": "picked up", "ask.done": "finished", "ask.failed": "gave up on", "ask.cancel": "cancelled",
  "ask.retry": "asked again", "undo": "undid a change to",
};

export async function page(main, tab) {
  const wrap = h("div.page.narrow");
  main.append(wrap);
  const tabs = h("div.tabs", [["account", "Account"], ["agents", "AI access"], ["activity", "Activity"]].map(([k, l]) =>
    h("a" + (tab === k ? ".on" : ""), { href: "#/settings/" + k }, l)));
  const body = h("div");
  wrap.append(h("div.head", h("h1", "Settings")), tabs, body);
  if (tab === "agents") return agents(body);
  if (tab === "activity") return activity(body);
  return account(body);
}

function account(body) {
  const name = h("input.text", { value: state.me.name });
  const cur = h("input.text", { type: "password", autocomplete: "current-password" });
  const nw = h("input.text", { type: "password", autocomplete: "new-password" });
  body.append(
    h("div.card", h("h3", "You"), h("p.muted", state.me.email, " · ", state.me.role),
      h("label.field", h("span", "Name"), name),
      btn("Save", async () => { try { state.me = (await patch("/auth/me", { name: name.value })).user; toast("Saved"); } catch (e) { fail(e); } }, "primary")),
    h("div.card", h("h3", "Password"),
      h("label.field", h("span", "Current password"), cur), h("label.field", h("span", "New password (10+ characters)"), nw),
      btn("Change password", async () => { try { await post("/auth/password", { current: cur.value, new: nw.value }); cur.value = nw.value = ""; toast("Password changed; other sessions were signed out."); } catch (e) { fail(e); } })),
    h("div.card", h("h3", "Sign out everywhere"), h("p.muted", "Ends every browser session and deletes every API key."),
      btn("Sign out everywhere", async () => {
        if (!(await confirmBox("Sign out everywhere?", "Every session and API key stops working, including agents and runners.", "Sign out everywhere"))) return;
        await post("/auth/logout-all"); location.hash = "#/login"; location.reload();
      }, "danger")));
}

async function agents(body) {
  const origin = location.origin;
  let fresh = null;
  async function draw() {
    const [k, r, ai] = await Promise.all([get("/keys"), get("/runners"), get("/ai").catch(() => ({}))]);
    const key = fresh || "shk_…";
    const nameIn = h("input.text", { placeholder: "Who uses it, e.g. Claude Code on laptop", style: { flex: 1 } });
    const scope = h("select.text", { style: { width: "auto" } }, h("option", { value: "full" }, "Full"), h("option", { value: "read" }, "Read-only"));
    body.replaceChildren(
      h("div.card", h("h3", "API keys"), h("p.muted", "One key per agent or computer. Agents connect to SmartShop's MCP server with it; the runner and scripts use it for the REST API."),
        fresh ? h("div.newkey", h("div", { style: { marginBottom: "6px", fontFamily: "var(--ui)" } }, "Copy it now; it won't be shown again."), fresh, " ", btn("Copy", () => copy(fresh), "sm")) : null,
        k.keys.length ? k.keys.map((x) => h("div.keyrow", icon("key"), h("div.grow", h("b", x.name), h("div.faint", { style: { fontSize: "12.5px" } }, `${x.prefix}… · ${x.scope} · used ${ago(x.last_used_at)}`)),
          h("button.iconbtn", { title: "Delete key", onclick: async () => { if (await confirmBox("Delete this key?", `Anything using “${x.name}” stops working.`)) { await del(`/keys/${x.id}`); draw(); } } }, icon("trash"))))
          : h("p.faint", "No keys yet."),
        h("div.row", { style: { marginTop: "12px" } }, nameIn, scope, btn("New key", async () => {
          try { const r2 = await post("/keys", { name: nameIn.value || "Agent", scope: scope.value }); fresh = r2.token; draw(); } catch (e) { fail(e); }
        }, "primary", "plus"))),
      h("div.card", h("h3", "Connect an agent (MCP)"), h("p.muted", "Then ask it things like “I'm building a server with my laptop, find useful accessories and push them to my Home Server collection.”"),
        h("div.hint", "Claude Code"), h("pre.snip", `claude mcp add --transport http smartshop ${origin}/mcp --header "Authorization: Bearer ${key}"`),
        h("div.hint", "Codex (~/.codex/config.toml), with the key in the SMARTSHOP_KEY environment variable"),
        h("pre.snip", `[mcp_servers.smartshop]\nurl = "${origin}/mcp"\nbearer_token_env_var = "SMARTSHOP_KEY"`),
        h("div.hint", "Any MCP client"), h("pre.snip", `URL: ${origin}/mcp  (streamable HTTP)\nHeader: Authorization: Bearer ${key}`)),
      h("div.card", h("h3", "Work through asks while you're away (runner)"),
        h("p.muted", "The runner runs on a machine that has Claude Code or Codex signed in. It takes the asks you queue here, starts the agent with SmartShop's MCP and web search, and closes the ask if the agent stops early. Standard library Python, nothing to install."),
        h("pre.snip", `curl -o ~/.local/bin/smartshop-runner ${origin}/runner.py && chmod +x ~/.local/bin/smartshop-runner\nmkdir -p ~/.config/smartshop && echo '${key}' > ~/.config/smartshop/key && chmod 600 ~/.config/smartshop/key\nsmartshop-runner --server ${origin} --key-file ~/.config/smartshop/key --agents claude,codex --region India`),
        h("div.hint", { style: { marginBottom: "6px" } }, "Runners seen"),
        r.runners.length ? r.runners.map((x) => h("div.keyrow", h("span", { class: x.online ? "ok" : "faint" }, h("span.dot" + (x.online ? ".live" : ""))),
          h("div.grow", h("b", x.name), h("div.faint", { style: { fontSize: "12.5px" } }, (x.agents.join(", ") || "any agent") + " · " + (x.online ? "online" : `last seen ${Math.round(x.last_seen_s / 60)} min ago`)))))
          : h("p.faint", "None yet.")),
      h("div.card", h("h3", "Local AI"), h("p.muted", "Verdicts on comparisons come from the server's own model through Ollama. It reads only the cards, never the web."),
        h("div", ai.enabled ? (ai.ready ? h("span.pill.ok", "Ready · " + ai.model) : h("span.pill.bad", ai.model + " isn't available")) : h("span.pill", "Turned off"))));
  }
  await draw();
}

async function activity(body) {
  async function draw() {
    const r = await get("/activity?limit=120");
    body.replaceChildren(r.activity.length ? h("div.panel", r.activity.map((a) => h("div.act" + (a.undone ? ".undone" : ""),
      h("div.what", h("span.who", a.who), " ", h("span.muted", ACTIONS[a.action] || a.action), " ", h("span", a.target),
        a.detail?.from != null ? h("span.muted", ` (${money(a.detail.from, state.currency)} → ${money(a.detail.to, state.currency)})`) : null),
      h("span.via", a.via), h("span.faint", { style: { fontSize: "12px", whiteSpace: "nowrap" } }, ago(a.at)),
      a.can_undo ? btn("Undo", async () => { try { await post(`/activity/${a.id}/undo`); toast("Undone"); draw(); } catch (e) { fail(e); } }, "sm ghost", "undo") : h("span", { style: { width: "64px" } }))))
      : h("div.empty", "Nothing has happened yet."));
  }
  await draw();
  return onLive(["activity"], () => draw().catch(() => {}));
}
