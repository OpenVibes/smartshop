from __future__ import annotations

import asyncio
import json
import os
import stat
import sys
import textwrap

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from smartshop_server import runner


async def _session(live, fn):
    async with streamablehttp_client(live.url + "/mcp", headers={"Authorization": f"Bearer {live.key}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()
            return await fn(s)


def call(live, tool_name, **args):
    async def go(s):
        res = await s.call_tool(tool_name, args)
        assert not res.isError, res.content[0].text
        return json.loads(res.content[0].text)
    return asyncio.run(_session(live, go))


def test_mcp_tools_end_to_end(live):
    names = asyncio.run(_session(live, lambda s: s.list_tools()))
    tools = {t.name for t in names.tools}
    assert {"add_product", "next_ask", "finish_ask", "compare_products", "add_offer"} <= tools
    r = call(live, "add_product", name="Acme NVMe 1TB", collections=["Home Server"], read_links=False,
             offers=[{"url": "https://a.example/n", "price": 5999}, {"url": "https://b.example/n", "price": 6249}],
             specs=[["Capacity", "1 TB"]], why="More space")
    assert r["product"]["best"]["price"] == 5999 and r["product"]["collections"] == ["Home Server"]
    pid = r["product"]["id"]
    r2 = call(live, "add_offer", product=pid, url="https://c.example/n", price=5899, read_link=False)
    assert r2["product"]["best"]["price"] == 5899
    ov = call(live, "shop_overview")
    assert ov["collections"][0]["name"] == "Home Server" and ov["key"] == "test-agent"
    acts = call(live, "recent_activity")["activity"]
    assert acts[0]["who"] == "test-agent" and acts[0]["via"] == "mcp"


def test_mcp_ask_flow(live):
    shop = live.app.state.shop
    from smartshop_server.db import Actor

    a = shop.create_ask(Actor("me", "web"), "Find a switch", "Home Server")
    got = call(live, "next_ask", worker="laptop")["ask"]
    assert got["id"] == a["id"]
    call(live, "ask_note", ask_id=a["id"], text="Looking")
    call(live, "add_product", name="Switch", offers=[{"url": "https://a.example/s", "price": 10}], ask_id=a["id"], read_links=False)
    done = call(live, "finish_ask", ask_id=a["id"], summary="One switch")["ask"]
    assert done["status"] == "done" and done["products"] == 1
    assert call(live, "next_ask", worker="laptop")["ask"] is None


def test_runner_runs_an_agent_and_closes_unfinished_asks(live, tmp_path):
    """A fake agent CLI that reads the brief from stdin, adds a card over REST, and exits without finishing."""
    shop = live.app.state.shop
    from smartshop_server.db import Actor

    a = shop.create_ask(Actor("me", "web"), "Find a lamp", "Desk")
    fake = tmp_path / "fake-agent"
    fake.write_text(textwrap.dedent(f"""\
        #!{sys.executable}
        import json, os, re, sys, urllib.request
        brief = sys.stdin.read()
        ask = re.search(r"Ask #(\\d+)", brief).group(1)
        assert "Find a lamp" in brief and "Collection: Desk" in brief
        mcp = json.load(open(sys.argv[sys.argv.index("--mcp") + 1]))
        key = mcp["mcpServers"]["smartshop"]["headers"]["Authorization"]
        body = json.dumps({{"name": "Lamp", "ask_id": int(ask), "offers": [{{"url": "https://a.example/l", "price": 999}}]}}).encode()
        req = urllib.request.Request("{live.url}/api/v1/products", data=body, headers={{"Authorization": key,
              "Content-Type": "application/json"}}, method="POST")
        urllib.request.urlopen(req).read()
        print("added a lamp, stopping")
        """))
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    cfg = tmp_path / "runner.json"
    cfg.write_text(json.dumps({"server": live.url, "key": live.key, "name": "test-box", "agents": "fake, claude",
                               "workdir": str(tmp_path / "work"),
                               "agent_settings": {"fake": {"cmd": [sys.executable, str(fake), "--mcp", "{mcp_file}"]}}}))
    assert runner.main(["--config", str(cfg), "--once"]) == 0
    got = shop.ask_row(a["id"])
    assert got["status"] == "done", got           # a card was added, so it's not a failure
    assert "stopped without finishing" in got["summary"] and "added a lamp" in got["summary"]
    assert not (tmp_path / "work" / f"smartshop-ask-{a['id']}" / "mcp.json").exists()   # the key file is removed


def test_runner_cancel_kills_agent(live, tmp_path):
    shop = live.app.state.shop
    from smartshop_server.db import Actor

    a = shop.create_ask(Actor("me", "web"), "Slow ask")
    fake = tmp_path / "slow"
    fake.write_text(f"#!{sys.executable}\nimport time\ntime.sleep(60)\n")
    fake.chmod(0o755)
    import threading
    import time

    def cancel_soon():
        time.sleep(1.5)
        shop.cancel_ask(Actor("me", "web"), a["id"])

    threading.Thread(target=cancel_soon, daemon=True).start()
    t0 = time.time()
    cfg = {"server": live.url, "key": live.key, "name": "b", "agents": ["slow"], "workdir": str(tmp_path / "w"),
           "check_seconds": 0.5, "agent_settings": {"slow": {"cmd": [sys.executable, str(fake)]}}}
    (tmp_path / "c.json").write_text(json.dumps(cfg))
    assert runner.main(["--config", str(tmp_path / "c.json"), "--once"]) == 0
    assert time.time() - t0 < 30
    assert shop.ask_row(a["id"])["status"] == "cancelled"
