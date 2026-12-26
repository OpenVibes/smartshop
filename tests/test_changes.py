"""Times, `changes` and alerts (docs/CHANGES.md), and that nothing an older client reads has changed.

tests/data holds a made-up shop saved by the last release, and what that release answered for it.
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from smartshop_server.app import create_app
from smartshop_server.db import SYSTEM, Actor
from smartshop_server.mcp_tools import Caller, Tools
from smartshop_server.notify import Notifier

from conftest import settings
from test_mcp_runner import _session, call

DATA = Path(__file__).parent / "data"
OLD = json.loads((DATA / "smartshop-0.1.0-answers.json").read_text())
ME, BOT = Actor("Sam", "web"), Actor("Desk agent", "mcp")


@pytest.fixture()
def old_app(tmp_path):
    (tmp_path / "data").mkdir()
    con = sqlite3.connect(tmp_path / "data" / "smartshop.sqlite")
    con.executescript((DATA / "smartshop-0.1.0.sql").read_text())
    con.close()
    return create_app(settings(tmp_path))


@pytest.fixture()
def old_shop(old_app):
    raw, _ = old_app.state.auth.issue(1, "key", "phone", "read")
    with TestClient(old_app) as c:
        c.headers["Authorization"] = f"Bearer {raw}"
        yield c


def added(old, new, where="") -> set[str]:
    """Everything old must still be there and equal; gives the names of the fields that came along."""
    if isinstance(old, dict):
        assert isinstance(new, dict) and set(old) <= set(new), where
        return (set(new) - set(old)).union(*(added(old[k], new[k], f"{where}.{k}") for k in old))
    if isinstance(old, list):
        assert isinstance(new, list) and len(old) == len(new), where
        return set().union(*(added(a, b, f"{where}[{i}]") for i, (a, b) in enumerate(zip(old, new))))
    assert old == new, where
    return set()


# ---------------------------------------------------------------- older clients, older databases

def test_every_old_answer_is_still_there(old_app, old_shop):
    for path, was in OLD["rest"].items():
        got = old_shop.get("/api/v1" + path)
        assert got.status_code == 200
        assert added(was, got.json(), path) <= {"updated_at", "deleted_at"}
    for path in ("/collections", "/activity?limit=5", "/categories", "/products"):      # and these byte for byte
        assert old_shop.get("/api/v1" + path).content == json.dumps(
            OLD["rest"][path], ensure_ascii=False, separators=(",", ":")).encode()
    me = Caller(old_app.state.auth.find_user("sam@example.com"), {"kind": "key", "scope": "full", "name": "Desk agent"})
    for name, args, was in OLD["mcp"]:
        assert added(was, json.loads(json.dumps(getattr(Tools(old_app), name)(me, **args))), name) <= {"created_at", "updated_at"}
    for scope, tools in OLD["tools"].items():
        now = {t.name: set(t.inputSchema["properties"]) for t in asyncio.run(old_app.state.mcp[scope].list_tools())}
        assert set(now) - set(tools) == {"changes"}
        assert all(set(args) <= now[name] <= set(args) | {"from", "to", "by"} for name, args in tools.items())


def test_an_old_database_keeps_every_row(old_app, tmp_path):
    before, after = sqlite3.connect(":memory:"), sqlite3.connect(tmp_path / "data" / "smartshop.sqlite")
    before.executescript((DATA / "smartshop-0.1.0.sql").read_text())
    for (table,) in before.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        columns = ", ".join(r[1] for r in before.execute(f"PRAGMA table_info({table})"))
        rows = f"SELECT {columns} FROM {table} ORDER BY rowid"
        assert before.execute(rows).fetchall() == after.execute(rows).fetchall(), table
    create_app(settings(tmp_path))                                                       # opening it again changes nothing
    assert after.execute("PRAGMA integrity_check").fetchone() == ("ok",)


def test_changes_reads_the_old_log(old_shop):
    rows = old_shop.get("/api/v1/changes?limit=200").json()["changes"]
    assert len(rows) == 24 and [r["id"] for r in rows] == sorted((r["id"] for r in rows), reverse=True)
    by = {r["id"]: r for r in rows}
    assert by[1] == {"id": 1, "at": "2026-12-01T04:20:00+00:00", "kind": "smartshop.collection.created",
                     "object": "collection:1", "title": "Home Server", "summary": "", "can_undo": True, "undone": False,
                     "actor": {"type": "me", "name": "Sam", "via": "web"}}
    assert by[9]["kind"] == "smartshop.product.updated" and by[9]["actor"] == {"type": "agent", "name": "Script", "via": "api"}
    assert by[12]["summary"] == "Price 2,149 → 1,999" and by[12]["object"] == "offer:3"
    assert by[12]["actor"] == {"type": "app", "name": "SmartShop", "via": "system"}
    assert by[14]["kind"] == "smartshop.product.deleted" and by[14]["title"] == "Gone lamp"
    assert by[17]["kind"] == "smartshop.product.restored" and by[17]["object"] == "product:4" and by[16]["undone"]
    assert all(r["object"] for r in rows)


# ---------------------------------------------------------------- ranges

def test_ranges_on_every_list(old_shop):
    def names(path, key, field="name"):
        r = old_shop.get("/api/v1" + path)
        assert r.status_code == 200, r.text
        return [x[field] for x in r.json()[key]]

    assert names("/products?from=2026-12-01T06:00&to=2026-12-01", "products") == ["Kept lamp"]
    assert names("/products?to=2026-12-01T05:10", "products") == ["UPS 650"]
    assert names("/products?by=updated&from=2026-12-01T06:00", "products") == ["Kept lamp", "Switch 8"]
    assert names("/products?trashed=true&from=2026-12-02", "products") == []
    assert names("/products?from=today", "products") == []
    assert names("/collections?from=2026-12-01T05:30", "collections") == ["Desk"]
    assert names("/collections/home-server?to=2026-12-01T05:10", "products") == ["UPS 650"]
    assert names("/comparisons?from=2026-12-02", "comparisons") == []
    assert names("/comparisons?by=updated&to=2026-12-01", "comparisons") == ["Shelf"]
    assert names("/asks?from=2026-12-01T08:00", "asks", "id") == [3, 2]
    assert names("/asks?status=open&from=2026-12-01T08:00", "asks", "id") == [3]
    assert names("/asks?by=updated&to=2026-12-01T05:50", "asks", "id") == [1]            # finished then; the old rows have no updated_at
    assert names("/activity?to=2026-12-01T04:30", "activity", "target") == ["Old ideas", "Home Server"]
    for path in ("/products", "/collections", "/asks", "/comparisons", "/activity", "/changes", "/collections/desk"):
        r = old_shop.get(f"/api/v1{path}?from=someday")
        assert r.status_code == 400 and "last 7 days" in r.json()["detail"], path
    assert old_shop.get("/api/v1/products?by=price").status_code == 400


def test_today_follows_the_apps_zone(tmp_path):
    app = create_app(settings(tmp_path, tz="Asia/Kolkata"))
    app.state.shop.create_collection(ME, "Desk")
    app.state.db.x("UPDATE activity SET t=1796151600")                                   # 1 December, 19:00 UTC
    changes = app.state.shop.changes.list
    assert changes("2026-12-01", "2026-12-01")["changes"] == []
    assert changes("2026-12-02")["changes"][0]["at"] == "2026-12-02T00:30:00+05:30"


def test_an_ask_says_when_it_last_changed(client):
    a = client.post("/api/v1/asks", json={"prompt": "Find a fan"}).json()["ask"]
    client.app.state.db.x("UPDATE asks SET created_at=1000, updated_at=1000")
    assert client.get("/api/v1/asks?by=updated&from=today").json()["asks"] == []
    client.post(f"/api/v1/asks/{a['id']}/notes", json={"text": "Looking"})
    got = client.get("/api/v1/asks?by=updated&from=today").json()["asks"]
    assert [x["id"] for x in got] == [a["id"]] and got[0]["updated_at"] > got[0]["created_at"]


# ---------------------------------------------------------------- changes

def test_filters_and_pages(old_shop):
    def ids(query):
        return [c["id"] for c in old_shop.get("/api/v1/changes?" + query).json()["changes"]]

    assert ids("kinds=product.deleted") == [16, 14] == ids("kinds=smartshop.product.deleted,comparison.deleted")
    assert ids("kinds=ask") == [24, 23, 22, 6, 4, 3] and ids("kinds=as") == [] and ids("kinds=smartshop&limit=2") == [24, 23]
    assert ids("actor=app") == [12] and ids("actor=desk%20agent&kinds=product") == [21, 20, 7, 5]
    assert ids("from=2026-12-01T04:20&to=2026-12-01T04:30") == [2, 1]
    seen, cursor = [], None
    while True:
        page = old_shop.get("/api/v1/changes", params={"limit": 4, "actor": "me", **({"cursor": cursor} if cursor else {})}).json()
        seen += [c["id"] for c in page["changes"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert seen == ids("actor=me&limit=200") and len(seen) == len(set(seen)) > 8
    assert old_shop.get("/api/v1/changes?cursor=nope").status_code == 400


def test_changes_needs_a_key_and_undo_says_what_it_did(client):
    pid = client.post("/api/v1/products", json={"name": "Dock"}).json()["product"]["id"]
    mine = client.get("/api/v1/changes").json()["changes"][0]
    client.post(f"/api/v1/activity/{mine['id']}/undo")
    top = client.get("/api/v1/changes").json()["changes"]
    assert (top[0]["kind"], top[0]["object"], top[0]["summary"]) == ("smartshop.product.deleted", f"product:{pid}", "Undid: New card")
    assert top[1]["undone"] and not top[1]["can_undo"]
    client.cookies.clear()
    assert client.get("/api/v1/changes").status_code == 401


def test_the_local_model_is_the_app(client):
    shop = client.app.state.shop
    ids = [shop.add_product(ME, n)["product"]["id"] for n in ("A", "B")]
    c = shop.create_comparison(ME, "Two", ids)
    shop.update_comparison(Actor("small-model (local)", "web", "app"), c["id"], verdict="A.")
    top = client.get("/api/v1/changes?limit=1").json()["changes"][0]
    assert top["actor"] == {"type": "app", "name": "small-model (local)", "via": "system"}


def test_over_mcp_the_argument_is_called_from(live):
    live.app.state.shop.add_product(BOT, "Dock")
    assert [c["title"] for c in call(live, "changes", **{"from": "today", "kinds": ["product"]})["changes"]] == ["Dock"]
    assert call(live, "changes", **{"from": "last month"})["changes"] == []
    assert call(live, "list_products", **{"from": "yesterday"})["products"] == []
    assert call(live, "list_products", **{"from": "last 24 hours", "by": "updated"})["products"][0]["updated_at"]

    async def look(s):
        return (await s.list_tools()).tools, await s.call_tool("list_asks", {"from": "whenever"})
    tools, bad = asyncio.run(_session(live, look))
    schema = {t.name: t.inputSchema["properties"] for t in tools}
    assert not any("from_" in p for p in schema.values())
    assert all({"from", "to", "by"} <= set(schema[t]) for t in schema if t.startswith("list_"))
    assert bad.isError and "last 7 days" in bad.content[0].text


def test_small_things_are_only_in_changes(client):
    shop = client.app.state.shop
    p = shop.add_product(ME, "Fan", offers=[{"url": "https://a.example/f", "price": 900}])["product"]
    a = shop.create_ask(ME, "Find a lamp")
    before = client.get("/api/v1/activity").json()
    client.patch(f"/api/v1/products/{p['id']}", json={"favorite": True})
    client.patch(f"/api/v1/products/{p['id']}", json={"favorite": True})
    client.patch(f"/api/v1/offers/{p['offers'][0]['id']}", json={"in_stock": False})
    client.app.state.db.x("UPDATE asks SET status='working', lease_until=0")
    shop.sweep_asks()
    assert client.get("/api/v1/activity").json() == before
    rows = client.get("/api/v1/changes?limit=3").json()["changes"]
    assert [(r["kind"], r["object"], r["summary"]) for r in rows] == [
        ("smartshop.ask.released", f"ask:{a['id']}", "Back in the queue, its agent went quiet"),
        ("smartshop.offer.updated", f"offer:{p['offers'][0]['id']}", "Changed in_stock"),
        ("smartshop.product.updated", f"product:{p['id']}", "Changed favorite")]


# ---------------------------------------------------------------- alerts

class Pingdesk:
    def __init__(self) -> None:
        self.got: list[dict] = []
        desk = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):  # noqa: N802
                alerts = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["alerts"]
                desk.got += alerts
                body = json.dumps({"accepted": [{"key": a["key"], "id": 1, "folded": False} for a in alerts], "rejected": []}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.server = HTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


def test_alerts(tmp_path):
    desk = Pingdesk()
    app = create_app(settings(tmp_path, notify_url=desk.url, notify_key="k"))
    shop, notifier = app.state.shop, app.state.shop.notifier
    shop.create_ask(ME, "Find a fan")
    shop.create_ask(BOT, "Find a lamp")
    p = shop.add_product(ME, "Fan", offers=[{"url": "https://a.example/f", "price": 900}])["product"]
    shop.update_offer(SYSTEM, p["offers"][0]["id"], price=800)
    shop.undo(ME, shop.log(ME, "product.trash", "Fan", {"product": p["id"]}, {"op": "restore", "table": "products", "id": p["id"]}))
    assert app.state.db.val("SELECT COUNT(*) FROM notify_outbox") == 6
    assert notifier.flush_once()["sent"] == 6
    desk.server.shutdown()
    assert [(a["kind"], a["needs"]) for a in desk.got] == [
        ("smartshop.ask.created", "agent"), ("smartshop.ask.created", "info"), ("smartshop.product.created", "info"),
        ("smartshop.offer.price_changed", "info"), ("smartshop.product.deleted", "info"), ("smartshop.product.restored", "info")]
    assert desk.got[0]["fetch"] == {"tool": "list_asks", "arguments": {"status": ""}}
    assert desk.got[3]["fetch"] == {"tool": "get_product", "arguments": {"product": p["id"]}} == desk.got[5]["fetch"]
    names = {t.name for t in asyncio.run(app.state.mcp["read"].list_tools())}
    assert {a["fetch"]["tool"] for a in desk.got} <= names


def test_no_alert_without_settings_or_without_the_change(app):
    shop, db = app.state.shop, app.state.db
    shop.create_ask(ME, "Find a fan")
    assert db.val("SELECT COUNT(*) FROM notify_outbox") == 0
    shop.notifier = Notifier("smartshop", db.path, "http://127.0.0.1:9", "k")
    before, heard = db.val("SELECT COUNT(*) FROM activity"), []
    shop.bus.publish = heard.append
    db.x("CREATE TRIGGER broken BEFORE INSERT ON notify_outbox BEGIN SELECT RAISE(ABORT, 'full'); END")
    with pytest.raises(sqlite3.Error):
        shop.create_ask(ME, "Find a lamp")
    assert db.val("SELECT COUNT(*) FROM asks") == 1 and db.val("SELECT COUNT(*) FROM activity") == before and heard == []
