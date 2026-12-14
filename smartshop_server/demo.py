"""A throwaway SmartShop with made-up products, stores and prices, for screenshots and layout checks.

Everything here is invented: product names, brands, stores and prices. Pictures are drawn with Pillow. A
ticker plays an agent working through an ask, so the live parts of the app move.
Sign in with demo@example.com / demo-password-1. SMARTSHOP_DEMO_TICK=0 stops the ticker.
"""

from __future__ import annotations

import asyncio
import io
import os
import random
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

from .db import Actor

EMAIL, PASSWORD = "demo@example.com", "demo-password-1"
YOU = Actor("Sam", "web")
AGENT = Actor("Claude Code on desk-pc", "mcp")
STORES = {"ByteKart": "bytekart.example", "Metro Bazaar": "metrobazaar.example", "Volt & Co": "voltandco.example",
          "Kirana Digital": "kiranadigital.example", "Gadget Haat": "gadgethaat.example"}


# ---------------------------------------------------------------------------- pictures

def draw(kind: str, color: str, seed: int = 0) -> bytes:
    from PIL import Image, ImageDraw, ImageFilter

    S = 800
    im = Image.new("RGB", (S, S), "#FFFFFF")
    shadow = Image.new("L", (S, S), 0)
    ImageDraw.Draw(shadow).ellipse((150, 560, 650, 640), fill=110)
    im.paste(Image.new("RGB", (S, S), "#D6D3CC"), mask=shadow.filter(ImageFilter.GaussianBlur(28)))
    d = ImageDraw.Draw(im)
    dark, light = "#1E1E22", "#F7F6F2"
    rnd = random.Random(seed)
    if kind == "switch":
        d.rounded_rectangle((130, 330, 670, 560), 26, fill=color)
        d.rounded_rectangle((130, 330, 670, 380), 26, fill=_shade(color, 1.15))
        for i in range(8):
            x = 170 + i * 58
            d.rounded_rectangle((x, 430, x + 42, 480), 5, fill=dark)
            d.ellipse((x + 15, 500, x + 27, 512), fill="#3DDC84" if rnd.random() > .3 else "#555")
    elif kind == "ups":
        d.rounded_rectangle((250, 170, 550, 600), 34, fill=color)
        d.rounded_rectangle((290, 220, 510, 330), 14, fill=dark)
        d.text((318, 255), "230V  65%", fill="#7CF0B4", font_size=36)
        d.ellipse((370, 400, 430, 460), fill=light)
        d.ellipse((388, 418, 412, 442), fill=color)
        for i in range(6):
            d.rounded_rectangle((300, 500 + i * 14, 500, 506 + i * 14), 3, fill=_shade(color, .8))
    elif kind == "ssd":
        d.rounded_rectangle((110, 340, 690, 470), 12, fill="#1F3A2E")
        for x in (170, 330, 470):
            d.rounded_rectangle((x, 362, x + 120, 448), 8, fill=dark)
        d.rounded_rectangle((420, 352, 640, 458), 10, fill=color)
        d.text((446, 390), "1TB", fill=light, font_size=34)
        for i in range(14):
            d.rectangle((640 + 0, 352 + i * 8, 690, 356 + i * 8), fill="#D9B24C")
        d.ellipse((110, 390, 140, 420), fill="#FFFFFF")
    elif kind == "stand":
        d.polygon([(170, 560), (630, 560), (560, 300), (240, 300)], fill=_shade(color, .9))
        d.polygon([(200, 300), (600, 300), (650, 250), (150, 250)], fill=color)
        for i in range(6):
            d.rounded_rectangle((260 + i * 50, 320, 290 + i * 50, 520), 10, fill="#FFFFFF")
    elif kind == "hub":
        d.rounded_rectangle((200, 360, 600, 500), 30, fill=color)
        for i in range(7):
            x = 230 + i * 50
            d.rounded_rectangle((x, 405, x + 34, 440), 4, fill=dark)
            d.ellipse((x + 12, 455, x + 22, 465), fill="#5BA8FF")
        d.line([(600, 430), (680, 430), (700, 300), (640, 210)], fill=dark, width=14, joint="curve")
    elif kind == "cable":
        pts = [(160, 300), (260, 520), (420, 260), (560, 520), (640, 300)]
        d.line(pts, fill=color, width=34, joint="curve")
        for x, y in (pts[0], pts[-1]):
            d.rounded_rectangle((x - 40, y - 70, x + 40, y + 10), 10, fill=_shade(color, .75))
            d.rectangle((x - 28, y - 100, x + 28, y - 70), fill="#D7D4CC")
    elif kind == "fan":
        d.rounded_rectangle((210, 210, 590, 590), 40, fill=color)
        d.ellipse((240, 240, 560, 560), fill=dark)
        for i in range(7):
            import math
            a = i * 2 * math.pi / 7
            cx, cy = 400 + 95 * math.cos(a), 400 + 95 * math.sin(a)
            d.ellipse((cx - 70, cy - 32, cx + 70, cy + 32), fill=_shade(color, 1.1))
        d.ellipse((350, 350, 450, 450), fill=_shade(color, .7))
    elif kind == "keyboard":
        d.rounded_rectangle((90, 330, 710, 540), 26, fill=color)
        for r in range(4):
            for c in range(12):
                x, y = 120 + c * 48, 355 + r * 44
                d.rounded_rectangle((x, y, x + 40, y + 36), 7, fill=_shade(color, 1.25) if (r + c) % 9 else "#FFB02E")
    elif kind == "mouse":
        d.ellipse((290, 230, 510, 600), fill=color)
        d.line([(400, 240), (400, 380)], fill=_shade(color, .7), width=6)
        d.rounded_rectangle((388, 290, 412, 340), 10, fill=dark)
    elif kind == "monitor":
        d.rounded_rectangle((140, 190, 660, 500), 18, fill=dark)
        d.rounded_rectangle((160, 210, 640, 470), 8, fill=color)
        d.rectangle((380, 500, 420, 570), fill="#55555C")
        d.rounded_rectangle((300, 565, 500, 590), 10, fill="#55555C")
    elif kind == "lamp":
        d.line([(300, 590), (330, 360), (520, 250)], fill=dark, width=22, joint="curve")
        d.polygon([(470, 210), (620, 260), (560, 340)], fill=color)
        d.ellipse((230, 570, 370, 610), fill=dark)
    elif kind == "battery":
        d.rounded_rectangle((260, 200, 540, 600), 46, fill=color)
        for i in range(4):
            d.ellipse((380, 260 + i * 34, 396, 276 + i * 34), fill="#3DDC84" if i < 3 else "#555")
        d.rounded_rectangle((350, 520, 450, 550), 8, fill=dark)
    else:  # adapter
        d.rounded_rectangle((270, 260, 530, 560), 40, fill=color)
        for x in (330, 450):
            d.rectangle((x, 190, x + 20, 260), fill="#BDB9B0")
        d.rounded_rectangle((330, 470, 470, 505), 6, fill=dark)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def _shade(hexcolor: str, f: float) -> str:
    h = hexcolor.lstrip("#")
    r, g, b = (min(255, int(int(h[i:i + 2], 16) * f)) for i in (0, 2, 4))
    return f"#{r:02X}{g:02X}{b:02X}"


# ---------------------------------------------------------------------------- data

def offer(store: str, slug: str, price: float | None, mrp: float | None = None, stock: bool | None = True,
          delivery: str = "") -> dict[str, Any]:
    return {"seller": store, "url": f"https://{STORES[store]}/p/{slug}", "price": price, "mrp": mrp, "in_stock": stock,
            "delivery": delivery}


HOME = [
    dict(name="Lumen GS-108 8-Port Gigabit Switch", brand="Lumen", category="Networking", kind="switch", color="#3A6FD8",
         summary="Unmanaged desktop switch, metal case, fanless.",
         why="Gives the laptop, the NAS and the TV box wired gigabit links instead of Wi-Fi.",
         specs=[["Ports", "8 × 1 GbE"], ["Power", "5 W"], ["Case", "Metal, fanless"], ["Warranty", "3 years"]],
         pros=["Silent", "Plug and play"], cons=["No VLANs"], rating=4.6, rating_count=2140,
         offers=[offer("ByteKart", "lumen-gs108", 2149, 2999, delivery="Tomorrow"), offer("Metro Bazaar", "gs108", 2299),
                 offer("Volt & Co", "lumen-gs-108", 2390, stock=False)], history=[2499, 2349, 2149]),
    dict(name="Tessel Guard 650VA Line-Interactive UPS", brand="Tessel", category="Power", kind="ups", color="#2B2D33",
         summary="Line-interactive UPS with AVR and USB status port.",
         why="Rides through short power cuts and lets the server shut down cleanly over USB.",
         specs=[["Capacity", "650 VA / 390 W"], ["Outlets", "4"], ["Backup", "≈ 18 min at 60 W"], ["Interface", "USB HID"],
                ["Warranty", "2 years"]],
         pros=["USB shutdown signal", "AVR"], cons=["Battery lasts ~3 years"], rating=4.3, rating_count=860,
         offers=[offer("Kirana Digital", "tessel-650", 3499, 4200), offer("ByteKart", "tessel-guard-650", 3650),
                 offer("Gadget Haat", "tessel650va", 3799)], history=[3999, 3799, 3499]),
    dict(name="Northcore NV2 1TB NVMe SSD (PCIe 4.0)", brand="Northcore", category="Storage", kind="ssd", color="#E8E4DA",
         summary="M.2 2280 NVMe drive for the laptop's second slot.",
         why="Space for photos, backups and containers without an external drive.",
         specs=[["Capacity", "1 TB"], ["Interface", "PCIe 4.0 ×4"], ["Read", "3,500 MB/s"], ["Endurance", "600 TBW"],
                ["Warranty", "5 years"]],
         pros=["Fast", "5-year warranty"], cons=["Runs warm without a heatsink"], rating=4.5, rating_count=5120,
         offers=[offer("Metro Bazaar", "nv2-1tb", 5999), offer("ByteKart", "northcore-nv2-1tb", 6249, 8999)],
         history=[6499, 5999]),
    dict(name="Airway Vented Aluminium Laptop Stand", brand="Airway", category="Cooling", kind="stand", color="#B9BDC4",
         summary="Six heights, open back for airflow.",
         why="Lifts the laptop so the fans pull cool air when it runs lid-closed all day.",
         specs=[["Material", "Aluminium"], ["Heights", "6"], ["Fits", "10–17 in"], ["Weight", "620 g"]],
         pros=["Sturdy", "Folds flat"], cons=["Rubber pads mark easily"], rating=4.4, rating_count=1290,
         offers=[offer("Gadget Haat", "airway-stand", 1299), offer("Volt & Co", "airway-vented", 1449)]),
    dict(name="Quillo 7-Port Powered USB 3.0 Hub", brand="Quillo", category="Accessories", kind="hub", color="#E9E6DF",
         summary="Seven USB-A ports with its own 36 W adapter.",
         why="Keeps backup drives powered without drawing from the laptop's ports.",
         specs=[["Ports", "7 × USB-A 5 Gbps"], ["Power", "36 W adapter"], ["Switches", "One per port"]],
         pros=["Per-port switches"], cons=["Bulky adapter"], rating=4.2, rating_count=430,
         offers=[offer("ByteKart", "quillo-7", 1899), offer("Kirana Digital", "quillo-hub-7", 1999)]),
    dict(name="Cat6 Flat Ethernet Cable 3 m (Pack of 2)", brand="Linkwell", category="Networking", kind="cable",
         color="#FFB02E", summary="Flat Cat6 patch cables.", why="To wire the switch to the laptop and the router.",
         specs=[["Length", "3 m"], ["Category", "Cat6"], ["Pack", "2"]], rating=4.5, rating_count=3110,
         offers=[offer("Metro Bazaar", "cat6-flat-3m", 399), offer("Gadget Haat", "cat6-3m-2", 449)]),
]
DESK = [
    dict(name="Hush K2 Low-Profile Mechanical Keyboard", brand="Hush", category="Input", kind="keyboard", color="#2A2B30",
         summary="75% wireless, quiet tactile switches.", specs=[["Layout", "75%"], ["Switches", "Tactile, quiet"],
         ["Battery", "4000 mAh"], ["Connection", "Bluetooth + 2.4 GHz"]], rating=4.7, rating_count=980,
         offers=[offer("ByteKart", "hush-k2", 6499, 7999), offer("Volt & Co", "hush-k2-75", 6999)]),
    dict(name="Pebble M3 Silent Wireless Mouse", brand="Pebble", category="Input", kind="mouse", color="#D9D4CA",
         summary="Silent clicks, one AA battery for a year.", specs=[["Sensor", "4000 DPI"], ["Battery", "1 × AA"]],
         rating=4.4, rating_count=2210, offers=[offer("Gadget Haat", "pebble-m3", 1199), offer("Metro Bazaar", "m3", 1249)]),
    dict(name="Vista 27Q 27-inch QHD IPS Monitor", brand="Vista", category="Displays", kind="monitor", color="#3E6E9E",
         summary="27 in 2560×1440, 75 Hz, USB-C 65 W.", specs=[["Size", "27 in"], ["Resolution", "2560 × 1440"],
         ["Ports", "USB-C 65 W, HDMI, DP"], ["Panel", "IPS"]], rating=4.5, rating_count=640,
         offers=[offer("Kirana Digital", "vista-27q", 18999, 24999), offer("ByteKart", "vista27q", 19499)],
         history=[20999, 19999, 18999], target=18500),
    dict(name="Arc LED Desk Lamp with Auto-Dimming", brand="Arc", category="Lighting", kind="lamp", color="#FFB02E",
         summary="Warm-to-cool LED arm lamp.", specs=[["Power", "10 W"], ["Colour temp", "2700–6500 K"]],
         rating=4.3, rating_count=310, offers=[offer("Volt & Co", "arc-lamp", 2499)]),
]
TRAVEL = [
    dict(name="Ampere 20,000 mAh 65 W USB-C Power Bank", brand="Ampere", category="Power", kind="battery", color="#2F6B4F",
         summary="Charges a laptop over USB-C PD.", specs=[["Capacity", "20,000 mAh"], ["Output", "65 W USB-C PD"]],
         rating=4.5, rating_count=1720, offers=[offer("ByteKart", "ampere-20k", 3299), offer("Metro Bazaar", "ampere65", 3399)]),
    dict(name="Globe 65 W GaN Travel Adapter", brand="Globe", category="Power", kind="adapter", color="#ECE8DF",
         summary="Three ports, swappable plugs.", specs=[["Output", "65 W"], ["Ports", "2 × USB-C, 1 × USB-A"]],
         rating=4.6, rating_count=540, offers=[offer("Gadget Haat", "globe-gan-65", 2799)]),
]
LATER = [
    dict(name="Kavach 600VA Offline UPS", brand="Kavach", category="Power", kind="ups", color="#7A2E2E",
         summary="Basic offline UPS, no USB.", why="A cheaper option if a clean automatic shutdown isn't needed.",
         specs=[["Capacity", "600 VA / 360 W"], ["Outlets", "3"], ["Backup", "≈ 12 min at 60 W"], ["Interface", "None"],
                ["Warranty", "1 year"]],
         pros=["Cheap"], cons=["No shutdown signal", "Louder"], rating=3.9, rating_count=2280,
         offers=[offer("Metro Bazaar", "kavach-600", 2599), offer("Kirana Digital", "kavach600va", 2749)]),
    dict(name="Brisa Twin 120 mm Cooling Pad", brand="Brisa", category="Cooling", kind="fan", color="#3B3F48",
         summary="Two quiet 120 mm fans under the laptop.", why="Keeps the CPU from throttling during long encodes.",
         specs=[["Fans", "2 × 120 mm"], ["Noise", "21 dB"], ["Power", "USB"]], rating=4.1, rating_count=770,
         offers=[offer("Gadget Haat", "brisa-twin", 1599), offer("ByteKart", "brisa-120-twin", 1699)]),
    dict(name="Northcore NV2 2TB NVMe SSD (PCIe 4.0)", brand="Northcore", category="Storage", kind="ssd",
         color="#E8E4DA", summary="The 2 TB variant.", why="Room to grow if the photo library keeps getting bigger.",
         specs=[["Capacity", "2 TB"], ["Interface", "PCIe 4.0 ×4"], ["Read", "3,500 MB/s"], ["Endurance", "1,200 TBW"],
                ["Warranty", "5 years"]], rating=4.5, rating_count=2470,
         offers=[offer("Metro Bazaar", "nv2-2tb", 10999), offer("Volt & Co", "nv2-2tb", 11499)]),
]


def _add(shop, actor: Actor, item: dict[str, Any], collection: str, ask_id: int | None = None, days_ago: float = 0):
    item = dict(item)
    kind, color, hist, target = item.pop("kind"), item.pop("color"), item.pop("history", None), item.pop("target", None)
    offers = item.pop("offers")
    name = item.pop("name")
    res = shop.add_product(actor, name, [collection], offers=offers, ask_id=ask_id, target_price=target,
                           image_base64=__import__("base64").b64encode(draw(kind, color, len(name))).decode(), **item)
    pid = res["product"]["id"]
    t = time.time() - days_ago * 86400
    shop.db.x("UPDATE products SET created_at=?, updated_at=? WHERE id=?", (t, t, pid))
    if hist:
        oid = res["product"]["offers"][0]["id"]
        shop.db.x("DELETE FROM prices WHERE offer_id=?", (oid,))
        n = len(hist)
        for i, p in enumerate(hist):
            shop.db.x("INSERT INTO prices(offer_id,price,at,by) VALUES(?,?,?,?)",
                      (oid, p, time.time() - (n - i) * 4 * 86400 + 3600, "SmartShop"))
    return pid


def seed(app) -> None:  # type: ignore[no-untyped-def]
    shop = app.state.shop
    auth = app.state.auth
    if not auth.has_users():
        auth.register(EMAIL, PASSWORD, "Sam")
    shop.create_collection(YOU, "Home Server", "Turning my old laptop into an always-on home server.", "🖥️", 25000)
    shop.create_collection(YOU, "Desk Setup", "Upgrades for the work desk.", "⌨️", 40000)
    shop.create_collection(YOU, "Travel Kit", "Charge everything from one bag.", "🧳")
    done = shop.create_ask(YOU, "I'm turning my old laptop into a home server. Find useful accessories: networking, "
                                "power backup, storage and cooling. Under ₹6,000 each, two stores per item if you can.",
                           "Home Server", 6000)
    shop.claim_ask(AGENT, AGENT.who, "", done["id"])
    pids = []
    for i, item in enumerate(HOME):
        pids.append(_add(shop, AGENT, item, "Home Server", done["id"], days_ago=3 - i * 0.1))
    shop.ask_note(AGENT, done["id"], "Plan: switch + cables, a UPS with USB shutdown, an NVMe drive, a vented stand.")
    shop.ask_note(AGENT, done["id"], "Checked three stores for each; Volt & Co shows the switch out of stock.")
    shop.finish_ask(AGENT, done["id"], "Added 6 cards. Best value: the Lumen 8-port switch at ByteKart (₹2,149). "
                                       "The Tessel UPS is the one to get if you want the server to shut down by itself "
                                       "during long cuts. I couldn't confirm stock at Gadget Haat for the UPS.")
    for i, item in enumerate(DESK):
        _add(shop, YOU, item, "Desk Setup", days_ago=6 - i)
    for i, item in enumerate(TRAVEL):
        _add(shop, YOU, item, "Travel Kit", days_ago=9 - i)
    kavach = _add(shop, AGENT, LATER[0], "Home Server", done["id"], days_ago=2.5)
    shop.update_product(YOU, pids[1], status="shortlist", favorite=True)
    shop.update_product(YOU, pids[0], status="bought")
    shop.create_comparison(AGENT, "UPS for the server", [pids[1], kavach], "Home Server",
                           "Get the Tessel Guard 650VA. Its USB port tells the server to shut down before the battery "
                           "runs out, and it backs up longer (≈18 vs 12 min at 60 W). The Kavach saves ₹900 but has no "
                           "shutdown signal and a 1-year warranty.\n- Kavach 600VA: fine for a router or modem only.\n"
                           "Buy at Kirana Digital (₹3,499, lowest in stock); check the battery date on delivery.")
    shop.create_ask(YOU, "A quiet cooling pad and a bigger SSD option for the server laptop.", "Home Server")
    shop.create_ask(YOU, "A USB-C dock for the desk that can drive the 27-inch monitor and charge at 65 W.",
                    "Desk Setup", 8000, "codex")


def _seen(shop: Any) -> None:
    """The demo's made-up runner reports in, like a real one does on every claim."""
    shop.db.set_meta("runners", {"desk-pc": {"at": time.time(), "agents": ["claude", "codex"], "key": "desk-pc"}})


async def tick(app) -> None:  # type: ignore[no-untyped-def]
    """Plays an agent working on the cooling-pad ask, then nudges a price now and then."""
    every = float(os.environ.get("SMARTSHOP_DEMO_TICK", "14"))
    if every <= 0:
        return
    shop = app.state.shop
    _seen(shop)
    await asyncio.sleep(every)
    _seen(shop)
    ask = await asyncio.to_thread(shop.claim_ask, AGENT, AGENT.who, "")
    if ask:
        steps = [("note", "Looking for laptop cooling pads under 22 dB and a 2 TB version of the NVMe drive."),
                 ("add", LATER[1]), ("note", "Found the 2 TB NV2 at two stores; Volt & Co is ₹500 more."),
                 ("add", LATER[2]),
                 ("finish", "Added a twin-fan cooling pad (21 dB) and the 2 TB NV2. The 2 TB is ₹10,999 at Metro "
                            "Bazaar, about ₹5,000 more than the 1 TB.")]
        for kind, val in steps:
            await asyncio.sleep(every)
            _seen(shop)
            if kind == "note":
                await asyncio.to_thread(shop.ask_note, AGENT, ask["id"], val)
            elif kind == "add":
                await asyncio.to_thread(_add, shop, AGENT, val, "Home Server", ask["id"])
            else:
                await asyncio.to_thread(shop.finish_ask, AGENT, ask["id"], val)
    rnd = random.Random(7)
    while True:
        await asyncio.sleep(every * 3)
        _seen(shop)
        offers = shop.db.q("SELECT id, price FROM offers WHERE price IS NOT NULL AND trashed_at IS NULL")
        if offers:
            o = rnd.choice(offers)
            new = round(o["price"] * rnd.choice([0.95, 0.97, 1.02]) / 10) * 10 - 1
            await asyncio.to_thread(shop.update_offer, Actor("SmartShop", "smartshop"), o["id"], price=new)


def run_demo(host: str, port: int) -> int:
    import uvicorn

    from .app import create_app
    from .config import Settings

    tmp = Path(tempfile.mkdtemp(prefix="smartshop-demo-"))
    try:
        st = Settings(data=tmp, bind=host, port=port, demo=True, ai=os.environ.get("SMARTSHOP_AI", "off") == "on",
                      refresh_hours=0)
        app = create_app(st)
        seed(app)
        print(f"SmartShop demo on http://{host}:{port}/app/  ({EMAIL} / {PASSWORD})")
        uvicorn.run(app, host=host, port=port, log_level="warning")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return 0
