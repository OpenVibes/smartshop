from __future__ import annotations

import json

import pytest

from smartshop_server import fetcher
from smartshop_server.db import Invalid

LD = """<html><head><title>Buy Acme Switch 8 : Example Store</title>
<link rel="canonical" href="{base}/p/acme-8">
<script type="application/ld+json">{ld}</script></head><body>hi</body></html>"""


def product_ld(price="2,149.00", avail="https://schema.org/InStock", image="/pic.png"):
    return json.dumps({"@context": "https://schema.org", "@graph": [{"@type": "BreadcrumbList"}, {
        "@type": "Product", "name": "Acme Switch 8-Port Gigabit", "brand": {"@type": "Brand", "name": "Acme"},
        "image": [image], "description": "Eight ports.", "aggregateRating": {"ratingValue": "4.6", "reviewCount": "210"},
        "offers": {"@type": "Offer", "price": price, "priceCurrency": "INR", "availability": avail}}]})


# ---------------------------------------------------------------- the link reader

def test_parse_json_ld_product():
    got = fetcher.parse_product(LD.format(base="https://shop.example", ld=product_ld()), "https://shop.example/p/acme-8?utm_source=x")
    assert got["name"] == "Acme Switch 8-Port Gigabit" and got["brand"] == "Acme"
    assert got["price"] == 2149.0 and got["currency"] == "INR" and got["in_stock"] == 1
    assert got["rating"] == 4.6 and got["rating_count"] == 210
    assert got["image_url"] == "https://shop.example/pic.png" and got["url"] == "https://shop.example/p/acme-8"


def test_parse_open_graph_and_amazon_fallback():
    og = """<meta property="og:title" content="Desk Lamp | Shop"><meta property="og:image" content="https://cdn.example/l.jpg">
    <meta property="product:price:amount" content="1499"><meta property="product:price:currency" content="INR">"""
    got = fetcher.parse_product(og, "https://www.lampstore.in/lamp")
    assert got["price"] == 1499 and got["image_url"] == "https://cdn.example/l.jpg" and got["seller"] == "Lampstore"
    amz = '<span id="productTitle">x</span><span class="a-price-whole">3,299</span><img data-old-hires="https://m.media.example/i.jpg">'
    got = fetcher.parse_product(amz, "https://www.amazon.in/dp/B000TEST")
    assert got["price"] == 3299 and got["seller"] == "Amazon" and got["image_url"].endswith("i.jpg")


def test_clean_url_and_sellers():
    assert fetcher.clean_url("https://www.amazon.in/dp/B0X/ref=sr_1_1?tag=aff-21&th=1&color=red#x") == \
        "https://www.amazon.in/dp/B0X?color=red"
    assert fetcher.seller_for("https://www.flipkart.com/x/p/itm") == "Flipkart"
    assert fetcher.seller_for("https://shop.mdcomputers.in/x") == "MD Computers"
    with pytest.raises(Invalid):
        fetcher.clean_url("javascript:alert(1)")


def test_private_addresses_are_refused():
    for url in ("http://127.0.0.1:8770/api", "http://169.254.169.254/latest", "http://10.0.0.1/", "http://100.64.0.1/x"):
        with pytest.raises(Invalid, match="private"):
            fetcher.read_link(url, allow_private=False)


def test_svg_pictures_are_refused():
    with pytest.raises(Invalid, match="SVG"):
        fetcher.to_webp(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>')


# ---------------------------------------------------------------- products, offers, prices

def test_add_from_link_reads_page_and_saves_picture(client, store):
    url = store.page("/p/acme-8", LD.format(base=store.url, ld=product_ld()))
    r = client.post("/api/v1/products", json={"offers": [{"url": url}], "read_links": True, "collections": ["Home Server"]})
    assert r.status_code == 200, r.text
    p = r.json()["product"]
    assert p["name"] == "Acme Switch 8-Port Gigabit" and p["best"]["price"] == 2149
    assert p["image"] and client.get(p["image"]).headers["content-type"] == "image/webp"
    assert p["collections"][0]["name"] == "Home Server" and p["rating"] == 4.6
    assert p["offers"][0]["checked_by"] == "SmartShop"


def test_merge_by_name_and_best_price(client):
    a = client.post("/api/v1/products", json={"name": "Lumen GS-108", "offers": [
        {"url": "https://a.example/p/1", "price": 2299}, {"url": "https://b.example/p/1", "price": 2149, "in_stock": False}]}).json()
    assert a["product"]["best"]["price"] == 2299          # out of stock doesn't count
    b = client.post("/api/v1/products", json={"name": "  lumen gs-108 ", "offers": [{"url": "https://c.example/p/9", "price": 1999}],
                                               "collections": ["Desk"]}).json()
    assert b["merged"] and b["product"]["id"] == a["product"]["id"]
    p = b["product"]
    assert p["stores"] == 3 and p["best"]["price"] == 1999 and p["spread"] == 300
    assert [c["name"] for c in p["collections"]] == ["Desk"]


def test_price_history_and_drops(client):
    pid = client.post("/api/v1/products", json={"name": "UPS 650", "offers": [{"url": "https://a.example/u", "price": 3999}]}).json()["product"]["id"]
    oid = client.get(f"/api/v1/products/{pid}").json()["product"]["offers"][0]["id"]
    for price in (3799, 3799, 3499):
        assert client.patch(f"/api/v1/offers/{oid}", json={"price": price}).status_code == 200
    o = client.get(f"/api/v1/products/{pid}").json()["product"]["offers"][0]
    assert [h["price"] for h in o["history"]] == [3999, 3799, 3499]
    assert o["previous_price"] == 3799 and o["low"] == 3499 and o["high"] == 3999
    ov = client.get("/api/v1/overview").json()
    assert [d["id"] for d in ov["drops"]] == [pid]


def test_two_drops_on_one_product_still_list_once(client):
    pid = client.post("/api/v1/products", json={"name": "Dock", "offers": [
        {"url": "https://a.example/d", "price": 5000}, {"url": "https://b.example/d", "price": 5200}]}).json()["product"]["id"]
    for o in client.get(f"/api/v1/products/{pid}").json()["product"]["offers"]:
        assert client.patch(f"/api/v1/offers/{o['id']}", json={"price": o["price"] - 300}).status_code == 200
    r = client.get("/api/v1/overview")
    assert r.status_code == 200 and [d["id"] for d in r.json()["drops"]] == [pid]


def test_price_check_keeps_the_store_name(client, store):
    url = store.page("/p/sw", LD.format(base=store.url, ld=product_ld()))
    pid = client.post("/api/v1/products", json={"name": "Acme Switch 8-Port Gigabit",
                                                 "offers": [{"url": url, "seller": "Kirana Digital", "price": 2500}]}).json()["product"]["id"]
    o = client.post(f"/api/v1/products/{pid}/check").json()["product"]["offers"][0]
    assert o["price"] == 2149 and o["seller"] == "Kirana Digital"


def test_target_price_marks_a_deal(client):
    pid = client.post("/api/v1/products", json={"name": "Monitor", "target_price": 19000,
                                                 "offers": [{"url": "https://a.example/m", "price": 18999}]}).json()["product"]["id"]
    assert client.get(f"/api/v1/products/{pid}").json()["product"]["deal"]


def test_check_offer_records_failures_without_raising(client, store):
    store.page("/blocked", "nope", 503)
    pid = client.post("/api/v1/products", json={"name": "X", "offers": [{"url": store.url + "/blocked", "price": 10}]}).json()["product"]["id"]
    r = client.post(f"/api/v1/products/{pid}/check").json()
    assert r["ok"] == 0 and "503" in r["errors"][0]
    assert "503" in r["product"]["offers"][0]["check_error"] and r["product"]["offers"][0]["price"] == 10


def test_redirect_to_private_address_is_refused(app, client, store):
    app.state.shop.allow_private = False
    with pytest.raises(Invalid):
        fetcher.read_link(store.url + "/x", allow_private=False)


def test_collections_basket_and_budget(client):
    client.post("/api/v1/collections", json={"name": "Home Server", "budget": 5000, "emoji": "🖥️"})
    for n, p in (("A", 1000), ("B", 2500)):
        client.post("/api/v1/products", json={"name": n, "collections": ["home-server"], "offers": [{"url": f"https://s.example/{n}", "price": p}]})
    skip = client.post("/api/v1/products", json={"name": "C", "collections": ["Home Server"], "offers": [{"url": "https://s.example/c", "price": 900}]}).json()
    client.patch(f"/api/v1/products/{skip['product']['id']}", json={"status": "skip"})
    c = client.get("/api/v1/collections/home-server").json()["collection"]
    assert c["products"] == 3 and c["basket"] == 3500 and c["budget"] == 5000
    r = client.get("/api/v1/collections/home-server?sort=price").json()["products"]
    assert [p["name"] for p in r] == ["C", "A", "B"]


def test_search_finds_by_seller_and_spec(client):
    client.post("/api/v1/products", json={"name": "SSD", "specs": [["Capacity", "1 TB"]], "offers": [{"url": "https://bytekart.example/s", "price": 5}]})
    assert len(client.get("/api/v1/products?q=bytekart").json()["products"]) == 1
    assert len(client.get("/api/v1/products?q=1 tb").json()["products"]) == 1
    assert client.get("/api/v1/products?q=nothing").json()["products"] == []


def test_trash_and_undo(client):
    pid = client.post("/api/v1/products", json={"name": "Gone", "offers": []}).json()["product"]["id"]
    client.delete(f"/api/v1/products/{pid}")
    assert client.get(f"/api/v1/products/{pid}").status_code == 404
    act = client.get("/api/v1/activity").json()["activity"][0]
    assert act["action"] == "product.trash" and act["can_undo"]
    assert client.post(f"/api/v1/activity/{act['id']}/undo").status_code == 200
    assert client.get(f"/api/v1/products/{pid}").status_code == 200
    assert client.post(f"/api/v1/activity/{act['id']}/undo").status_code == 409


# ---------------------------------------------------------------- comparisons

def test_compare_lines_up_specs(client):
    ids = [client.post("/api/v1/products", json={"name": n, "specs": s, "offers": [{"url": f"https://s.example/{n}", "price": p}]}).json()["product"]["id"]
           for n, s, p in (("A", [["Capacity", "1 TB"], ["Warranty", "5 years"]], 10), ("B", [["capacity", "2 TB"], ["Warranty", "5 years"]], 20))]
    v = client.post("/api/v1/compare", json={"products": ids}).json()["view"]
    assert v["cheapest"] == 10
    rows = {r["key"]: r for r in v["specs"]}
    assert rows["Capacity"]["values"] == ["1 TB", "2 TB"] and rows["Capacity"]["differs"]
    assert not rows["Warranty"]["differs"]
    c = client.post("/api/v1/comparisons", json={"products": ids, "name": "Drives"}).json()["comparison"]
    assert c["view"]["items"][0]["id"] == ids[0]
    assert client.post("/api/v1/comparisons", json={"products": ids[:1]}).status_code == 400


# ---------------------------------------------------------------- asks

def test_ask_lifecycle(app, client):
    a = client.post("/api/v1/asks", json={"prompt": "Find a UPS", "collection": "Home Server", "budget": 5000}).json()["ask"]
    assert a["status"] == "queued" and a["collection"]["name"] == "Home Server"
    got = client.post("/api/v1/asks/claim", json={"worker": "box", "agents": ["claude"]}).json()
    assert got["ask"]["id"] == a["id"] and got["ask"]["status"] == "working" and got["ask"]["currency"] == "INR"
    assert client.post("/api/v1/asks/claim", json={"worker": "box2", "agents": ["claude"]}).json()["ask"] is None
    p = client.post("/api/v1/products", json={"name": "UPS", "offers": [{"url": "https://s.example/u", "price": 3000}]}).json()
    r = app.state.shop.add_product(app.state.shop and __import__("smartshop_server.db", fromlist=["Actor"]).Actor("agent", "mcp"),
                                   "UPS 2", None, ask_id=a["id"])
    assert r["product"]["collections"][0]["name"] == "Home Server"
    client.post(f"/api/v1/asks/{a['id']}/notes", json={"text": "Halfway"})
    done = client.post(f"/api/v1/asks/{a['id']}/finish", json={"summary": "Added 1."}).json()["ask"]
    assert done["status"] == "done" and done["products"] == 1 and done["notes"][-1]["text"] == "Halfway"
    assert client.get("/api/v1/runners").json()["runners"][0]["name"] == "box"


def test_ask_for_another_agent_waits_and_cancel_stops_writes(app, client):
    a = client.post("/api/v1/asks", json={"prompt": "dock", "agent": "codex"}).json()["ask"]
    assert client.post("/api/v1/asks/claim", json={"worker": "w", "agents": ["claude"]}).json()["ask"] is None
    assert client.post("/api/v1/asks/claim", json={"worker": "w", "agents": ["claude", "codex"]}).json()["agent"] == "codex"
    client.post(f"/api/v1/asks/{a['id']}/cancel")
    assert client.post(f"/api/v1/asks/{a['id']}/notes", json={"text": "x"}).status_code == 409
    assert client.post(f"/api/v1/asks/{a['id']}/lease").json()["status"] == "cancelled"


def test_expired_lease_goes_back_to_queue(app, client):
    a = client.post("/api/v1/asks", json={"prompt": "something"}).json()["ask"]
    client.post("/api/v1/asks/claim", json={"worker": "w"})
    app.state.db.x("UPDATE asks SET lease_until=0 WHERE id=?", (a["id"],))
    assert app.state.shop.sweep_asks() == 1
    assert client.get(f"/api/v1/asks/{a['id']}").json()["ask"]["status"] == "queued"


# ---------------------------------------------------------------- auth and guard

def test_auth_guard(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        assert c.get("/api/v1/health").json()["app"] == "smartshop"
        assert c.get("/api/v1/overview").status_code == 401
        c.post("/api/v1/auth/register", json={"email": "a@example.com", "password": "long-enough-pw"})
        assert c.post("/api/v1/collections", json={"name": "x"}).status_code == 403   # no X-SmartShop header
        assert c.post("/api/v1/collections", json={"name": "x"}, headers={"X-SmartShop": "1"}).status_code == 200
        assert c.post("/api/v1/auth/register", json={"email": "b@example.com", "password": "long-enough-pw"}).status_code in (401, 403)
        assert c.get("/runner.py").text.startswith("#!/usr/bin/env python3")
        assert c.get("/api/v1/images/../../smartshop.sqlite").status_code == 404


def test_read_only_key(app, client):
    user = app.state.auth.find_user("owner@example.com")
    raw, _ = app.state.auth.issue(user["id"], "key", "reader", "read")
    h = {"Authorization": f"Bearer {raw}"}
    assert client.get("/api/v1/products", headers=h).status_code == 200
    assert client.post("/api/v1/collections", json={"name": "y"}, headers=h).status_code == 403
