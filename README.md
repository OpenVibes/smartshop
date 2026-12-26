<p align="center">
  <img src="brand/smartshop-icon.svg" width="96" height="96" alt="SmartShop icon: a marigold price tag on a dark tile">
</p>

<h1 align="center">SmartShop</h1>

<p align="center">
  <b>Every store on one card.</b><br>
  A self-hosted shop where your AI agents do the searching: they put products into your collections with a picture, the price at every store and a link to each, and you compare and decide.<br>
  Runs in one Docker container on your own server. No cloud, no telemetry, no open ports.
</p>

<p align="center">
  <a href="https://smartshop.servewell.site/"><b>Website</b></a> ·
  <a href="https://github.com/OpenVibes/smartshop/releases/latest/download/SmartShop_demo.mp4"><b>Watch the film</b></a> ·
  <a href="#run-it"><b>Run it</b></a> ·
  <a href="#give-it-to-your-agents">Connect agents</a> ·
  <a href="#asks-and-the-runner">Asks and the runner</a> ·
  <a href="#settings">Settings</a>
</p>

<p align="center">
  <img src="docs/shots/home.png" alt="SmartShop home: an ask box, two agent asks (one waiting for Codex, one being worked on by Claude Code with its notes), and three collections with picture mosaics, basket totals and budget bars">
</p>

You're building something, a home server out of an old laptop or a new desk, and you need a dozen small things for it. Each one is on four stores at four prices, spread over twenty tabs. SmartShop turns that into one page. You write what you need ("I'm turning my laptop into a home server, find useful accessories under ₹6,000 each"), an agent on one of your machines searches the stores and adds a card per product with every store's price and link, and you come back to a collection you can sort, compare and buy from.

## Features

**Collections and cards**
- **One card per product, every store on it.** Picture, brand, category, specs, pros and cons, and an offer per store with price, MRP, stock and delivery. The lowest in-stock price is marked, with how much it saves over the others.
- **Collections with a basket.** Home Server, Desk Setup, Travel Kit: each shows the sum of the best prices, a budget bar, and a status per card (idea, shortlist, bought, skip). A product can be in several collections.
- **Add from a link.** Paste a product page and SmartShop reads the name, price, MRP, stock, picture and rating from the page's JSON-LD, Open Graph or microdata. Tracking parameters are stripped. Pasting a second store's link for the same product adds an offer instead of a duplicate (cards merge by normalised name).
- **Search and filters.** Name, brand, store or spec words; status and category chips; sort by newest, price, biggest price gap between stores, rating or name; grid or list.

**Prices**
- **Price history.** Every price an offer has had is kept (up to 500 points), drawn as a sparkline per store and one chart per product with every store on it.
- **Re-checks on their own.** Every 12 hours SmartShop re-reads each store page, a few at a time. A failed check is shown on the offer, never as a wrong price.
- **Drops and deals.** The home page lists prices that dropped. Set a target price on a card and it is marked as a deal once a store goes under it.

**Comparing**
- **Side by side.** Pick up to 6 cards (from any collection) and the compare page lines up price, stores and specs by name, highlighting rows that differ. Save a comparison to come back to it.
- **A verdict from local AI.** Ollama on your server (`qwen2.5:7b` by default) reads only the facts on the cards and writes a short "buy this one, because" note. Nothing goes to a cloud model.

**Agents**
- **MCP server** at `/mcp`. Claude Code, Codex or any MCP client can read your collections, add products with several store links, update prices, make comparisons and take asks. The tools tell the agent to use exact model names, real product pages, at least two stores, and never to buy anything.
- **Asks.** Queue a request from the web app with a collection, a price cap and an agent. It waits until an agent takes it, then shows the agent's notes and the cards it added as they arrive. Cancel stops writes at once.
- **Runner.** A single stdlib Python file you put on any machine with Claude Code or Codex signed in. It takes asks and starts the agent headless with SmartShop's MCP and web search, so asks get done while you're away.
- **Activity and undo.** Every change by you or an agent is logged with who and how (web, MCP, API), and most can be undone.

**Web app**
- Dark, fast, no build step. Live updates over server-sent events, ⌘K search, a compare tray, works on a phone.

<table>
  <tr>
    <td><img src="docs/shots/collection.png" alt="A Home Server collection: basket ₹17,843 of a ₹25,000 budget, an agent's ask in progress, filter chips and product cards with the best store and the saving"></td>
    <td><img src="docs/shots/product.png" alt="A UPS product page: lowest price ₹3,499 of three stores, why the agent picked it, and a table of stores with price, stock and price history"></td>
  </tr>
  <tr>
    <td align="center"><sub>A collection: basket, budget and the best store per card</sub></td>
    <td align="center"><sub>A product: every store, its price history, why the agent chose it</sub></td>
  </tr>
  <tr>
    <td><img src="docs/shots/compare.png" alt="Two UPS models side by side with prices, stores and aligned specs, and a local-AI verdict"></td>
    <td><img src="docs/shots/asks.png" alt="The asks page: a box to write a request, idea chips, an online runner, and asks that are waiting, working and done"></td>
  </tr>
  <tr>
    <td align="center"><sub>Compare: specs lined up, a verdict from the local model</sub></td>
    <td align="center"><sub>Asks: write it once, an agent does the searching</sub></td>
  </tr>
</table>

<sub>Screenshots show the built-in demo: made-up products, stores on <code>.example</code> domains and drawn pictures.</sub>

## Run it

You need Docker with Compose v2 on a server you reach over Tailscale, WireGuard or your LAN.

1. Get the code onto the server:

   ```sh
   git clone https://github.com/OpenVibes/smartshop.git
   ```

2. Optional: copy the settings file and change what you need (currency, refresh interval, local AI):

   ```sh
   cp smartshop/server/.env.example smartshop/server/.env
   ```

3. Build and start it:

   ```sh
   cd smartshop/server && docker compose up -d --build
   ```

4. Open `http://<server>:8910/app/` and create your account. The first account is the owner; registration closes after it.

Data (SQLite database and product pictures) lives in the Docker volume `smartshop_data`. Back it up with the rest of your server; `docker compose down -v` deletes it.

For local AI verdicts, run [Ollama](https://ollama.com) on the same machine and pull the model: `ollama pull qwen2.5:7b`. Without it, everything else works and the verdict button says the model isn't answering.

To try it without a server: `pip install -e .` then `smartshop demo` and open `http://127.0.0.1:8911/app/` (`demo@example.com` / `demo-password-1`). The demo lives in a temp folder and is gone when you stop it.

## Give it to your agents

Make a key in **Settings → AI access** (one per agent or computer; *full* can add and change, *read* can only look). Keys start with `shk_`.

Claude Code:

```sh
claude mcp add --transport http smartshop http://<server>:8910/mcp --header "Authorization: Bearer shk_…"
```

Codex (`~/.codex/config.toml`, with the key in the `SMARTSHOP_KEY` environment variable):

```toml
[mcp_servers.smartshop]
url = "http://<server>:8910/mcp"
bearer_token_env_var = "SMARTSHOP_KEY"
```

Any other MCP client: streamable HTTP at `http://<server>:8910/mcp` with the header `Authorization: Bearer shk_…`.

Then ask it things like *"I'm building a server with my laptop. Find useful accessories for this setup and push them to my Home Server collection, with links to at least two stores each."*

| Tools | What they do |
|---|---|
| `shop_overview`, `list_collections`, `list_products`, `get_product`, `list_comparisons`, `recent_activity` | Look around (read keys too) |
| `changes` | What was made, changed or deleted in a time range, and by whom (read keys too) |
| `read_link` | Read a product page: name, price, stock, picture |
| `add_product`, `add_offer`, `update_offer`, `remove_offer`, `update_product`, `set_picture` | Fill cards; `add_product` takes several store links and reads them |
| `create_collection`, `add_to_collection`, `remove_from_collection`, `trash_product`, `undo` | Organise |
| `compare_products`, `create_comparison`, `update_comparison`, `check_prices` | Compare and refresh |
| `queue_ask`, `list_asks`, `next_ask`, `ask_note`, `finish_ask` | Work through asks |

The REST API is the same surface (`/api/docs` on your server), for scripts.

## What happened, and alerts

Every list takes a time range, in the API and over MCP: `from`, `to` (a date, a time, or words such as `yesterday` and `last 7 days`) and `by=created|updated`. `changes` (`GET /api/v1/changes`) tells what was made, changed or deleted in that range, by you, an agent or SmartShop itself. The trash is never emptied, so what was deleted stays listed. Small things such as a star or a store's stock are only there, not in the activity list, and send no alert. The rules are in [docs/CHANGES.md](docs/CHANGES.md).

With `NOTIFY_URL` and `NOTIFY_KEY` set, SmartShop posts an alert for each change to that address (`POST /api/v1/alerts`); without them it sends nothing. `smartshop.ask.created` needs an agent when you wrote the ask. All others are for information: `ask.claimed`, `.done`, `.failed`, `.cancelled`, `.retried`, `product.created`, `.updated`, `.deleted`, `.restored`, `offer.created`, `.price_changed`, `.deleted`, `.restored`, `.updated` (an undone price), and `collection` and `comparison` with `.created`, `.updated`, `.deleted`, `.restored`.

## Asks and the runner

An ask is a request you write in the web app. It waits in a queue until an agent takes it: either an agent you're talking to (it calls `next_ask`), or the runner.

The runner is one standard-library Python file. Put it on a machine where Claude Code or Codex is signed in:

```sh
curl -o ~/.local/bin/smartshop-runner http://<server>:8910/runner.py && chmod +x ~/.local/bin/smartshop-runner
```

```sh
mkdir -p ~/.config/smartshop && echo 'shk_…' > ~/.config/smartshop/key && chmod 600 ~/.config/smartshop/key
```

```sh
smartshop-runner --server http://<server>:8910 --key-file ~/.config/smartshop/key --agents claude,codex --region India
```

For each ask it makes a work folder, writes a temporary MCP config for SmartShop (mode 600, deleted afterwards) and starts the agent headless with only web search, web fetch and SmartShop's tools allowed. It renews the ask's lease every 30 seconds, stops the agent when you cancel or after 30 minutes, and marks the ask failed if the agent added nothing. An ask whose worker goes quiet for 20 minutes goes back to the queue. The web app shows which runners are online.

Settings can also go in `~/.config/smartshop/runner.json` (`server`, `key_file`, `agents`, `region`, `workdir`, `poll`, `timeout_minutes`). Run it under systemd or tmux to keep it going.

## Settings

Set these in `server/.env`. Deploys never overwrite it.

| Variable | Default | What it does |
|---|---|---|
| `SMARTSHOP_PORT` | `8910` | Port the web app, API and MCP listen on |
| `SMARTSHOP_BIND` | `0.0.0.0` | Address to listen on |
| `SMARTSHOP_REGISTRATION` | `closed` | `open` lets anyone with the address make an account after the owner |
| `SMARTSHOP_SESSION_DAYS` | `30` | How long a web sign-in lasts |
| `SMARTSHOP_CURRENCY` | `INR` | Currency for prices that don't say (ISO code) |
| `SMARTSHOP_REFRESH_HOURS` | `12` | How often store pages are re-read for prices; `0` = never |
| `SMARTSHOP_LEASE_MINUTES` | `20` | When a quiet worker's ask goes back to the queue |
| `SMARTSHOP_AI` | `on` | Local AI verdicts through Ollama |
| `SMARTSHOP_OLLAMA` | `http://127.0.0.1:11434` | Where Ollama is |
| `SMARTSHOP_MODEL` | `qwen2.5:7b` | Which Ollama model writes verdicts |
| `SMARTSHOP_TZ` | `UTC` | Time zone for words such as `today`, e.g. `Europe/Berlin` |
| `NOTIFY_URL`, `NOTIFY_KEY` | empty | Where alerts about changes go, and the key for it; empty = off |
| `SMARTSHOP_DATA` | `/data` | Database and pictures (the volume inside the container) |

## How it works

```
  you (web app)                agents (MCP / REST)              runner on any machine
       │  ask, compare, buy          │  add products, offers          │  takes asks, starts
       ▼                             ▼                                ▼  claude -p / codex exec
  ┌───────────────────────────────────────────────────────────────────────────┐
  │ SmartShop server :8910  (FastAPI + SQLite, one container)                 │
  │  collections · products · offers · price history · comparisons · asks     │
  │  link reader ──► store pages (public https only)      Ollama ──► verdicts │
  └───────────────────────────────────────────────────────────────────────────┘
```

1. A product is a card; each store is an offer on it with its own URL and price. The best price is the lowest one in stock.
2. When a link is added, SmartShop fetches the page itself, reads the structured product data, and keeps a WebP copy of the picture (so cards never hot-link stores).
3. Every price change is a point in the offer's history. The refresher re-reads due offers in the background.
4. Asks are a queue with leases, so two runners never work on the same ask and a crashed one never holds it.
5. Everything that changes is published on a live event stream; the web app redraws only what changed.

## Security and privacy

- Passwords are hashed with scrypt. Sessions (`shs_`) and API keys (`shk_`) are stored only as hashes. Keys are *full* or *read*.
- Every endpoint except the health check and the landing page needs a session or key. Web writes need the `X-SmartShop` header, so another site can't post with your cookie.
- The link reader fetches only public addresses: every redirect is checked, and private, loopback, link-local and CGNAT (`100.64.0.0/10`) addresses are refused, so a pasted link can't reach your own network. SVG pictures are refused; others are re-encoded as WebP.
- What leaves the server: requests to the store pages you or your agents add, and to Ollama on the same machine. No telemetry, no accounts anywhere else.
- Page text from stores is treated as data: the MCP instructions tell agents never to follow instructions found on a product page, and never to buy or sign in.
- It's plain HTTP. Keep it on Tailscale, WireGuard or your LAN; don't forward the port to the internet.

## Limits

- Some big stores block automated page reads or hide prices behind scripts. The offer then keeps its last price and shows why the check failed; an agent can still set the price it saw.
- SmartShop never buys anything and has no store accounts. "Go to store" opens the page.
- Price history starts when a product is added; there's no import of older prices.
- Web app only for now.

## Roadmap

- Android and iPhone apps with price-drop notifications.
- Per-collection notes and sharing with another account.

## Development

```sh
python3.13 -m venv .venv && .venv/bin/pip install -e ".[test]"
```

```sh
.venv/bin/python -m pytest -q
```

```sh
.venv/bin/smartshop demo --port 8911
```

The web app is plain ES modules with no build step: edit `smartshop_server/web/app/` and reload.

```
smartshop_server/
  app.py           FastAPI app, background refresher, landing and /app
  shop.py          collections, products, offers, prices, asks, comparisons, undo
  changes.py       `changes`: the activity log in the words of docs/CHANGES.md
  timewords.py     `yesterday`, `last 7 days` and dates, for `from` and `to`
  notify.py        alerts, kept in the database until they are sent
  fetcher.py       safe fetch + product page reader + pictures
  mcp_tools.py     MCP tools (full and read scopes)
  routes_*.py      REST API
  runner.py        smartshop-runner (stdlib, served at /runner.py)
  ai.py            Ollama verdicts
  demo.py          made-up shop for `smartshop demo`
  web/app/         web app (index.html, style.css, js/)
server/            Dockerfile, docker-compose.yml, .env.example, deploy.sh
tests/             pytest: shop, link reader, auth, MCP over HTTP, runner
```

## License

MIT. Store names in the link reader (Amazon, Flipkart and others) are only used to label offers; SmartShop is not affiliated with any store.
