"""The shop: collections, product cards with offers from many stores, price history, asks for agents,
comparisons, and an activity log where every change says who made it and most can be undone.

All accounts on one server share one shop (a household). Every method takes an `Actor` for the log.
"""

from __future__ import annotations

import base64
import hashlib
import re
import time
from functools import wraps
from pathlib import Path
from typing import Any, Callable

from . import changes, fetcher, timewords
from .bus import Bus
from .db import DB, SYSTEM, Actor, Conflict, Invalid, NotFound, iso, jdump, jload
from .notify import Notifier

STATUSES = ("idea", "shortlist", "bought", "skip")
ASK_STATES = ("queued", "working", "done", "failed", "cancelled")
MAX_COMPARE = 6
# When an ask last changed. Rows from before 0.1.1, or written by an older version since, have no `updated_at`.
ASK_UPDATED = "MAX(COALESCE(updated_at,0),COALESCE(started_at,0),COALESCE(finished_at,0),created_at)"


def slugify(text: str, fallback: str = "collection") -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")[:48]
    return s or fallback


def norm(name: str) -> str:
    return re.sub(r"\s+", " ", (name or "").strip().lower())


def _clip(v: Any, n: int) -> str:
    return re.sub(r"[ \t]+", " ", str(v or "")).strip()[:n]


def _price(v: Any, what: str = "price") -> float | None:
    if v is None or v == "":
        return None
    p = fetcher.parse_price(v)
    if p is None or p > 1e9:
        raise Invalid(f"{what} must be a positive number.")
    return round(p, 2)


def _list(v: Any, n: int = 12, each: int = 200) -> list[str]:
    if isinstance(v, str):
        v = [x for x in re.split(r"\n|;", v)]
    return [_clip(x, each) for x in (v or []) if _clip(x, each)][:n]


def _specs(v: Any) -> list[list[str]]:
    out: list[list[str]] = []
    if isinstance(v, dict):
        v = list(v.items())
    for item in v or []:
        if isinstance(item, dict):
            k, val = item.get("key") or item.get("name"), item.get("value")
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            k, val = item
        elif isinstance(item, str) and ":" in item:
            k, val = item.split(":", 1)
        else:
            continue
        k, val = _clip(k, 60), _clip(val, 200)
        if k and val:
            out.append([k, val])
    return out[:40]


def together(fn: Callable[..., Any]) -> Callable[..., Any]:
    """The change, its line in the log and its alert are saved in one transaction, or none of them."""
    @wraps(fn)
    def run(self: "Shop", *a: Any, **kw: Any) -> Any:
        with self.db.tx():
            return fn(self, *a, **kw)
    return run


class Shop:
    def __init__(self, db: DB, data: Path, bus: Bus, currency: str = "INR", allow_private_fetch: bool = False,
                 lease_minutes: float = 20.0, tz: str = "UTC", notifier: Notifier | None = None):
        self.db, self.bus, self.currency = db, bus, currency
        self.tz, self.notifier = timewords.zone(tz), notifier or Notifier("smartshop", db.path)
        self.changes = changes.Changes(db, tz)
        self.images = data / "images"
        self.images.mkdir(parents=True, exist_ok=True)
        self.allow_private = allow_private_fetch
        self.lease = lease_minutes * 60
        self.read_link: Callable[[str], dict[str, Any]] = lambda u: fetcher.read_link(u, self.allow_private)
        self.get_image: Callable[[str], bytes] = lambda u: fetcher.fetch_image(u, self.allow_private)

    # ================================================================== activity

    def publish(self, event: dict[str, Any]) -> None:
        """Tell the browsers, once the change is saved."""
        self.db.after(lambda: self.bus.publish(event))

    @together
    def log(self, a: Actor, action: str, target: str, detail: dict[str, Any] | None = None,
            undo: dict[str, Any] | None = None, quiet: bool = False) -> int:
        """Every change passes here: a line in the log, and an alert when they are switched on. Small things are
        `quiet`: only `changes` lists them."""
        t = time.time()
        aid = self.db.x("INSERT INTO activity(t,who,via,action,target,detail,undo,actor_type,quiet) "
                        "VALUES(?,?,?,?,?,?,?,?,?)",
                        (t, a.who[:80], a.via, action, target[:200], jdump(detail or {}),
                         jdump(undo) if undo else None, a.kind, 1 if quiet else None)).lastrowid
        if quiet:
            return aid
        if self.notifier.enabled:
            self._alert(a, action, target, detail or {}, t)
        self.publish({"type": "activity", "id": aid, "action": action})
        return aid

    def _alert(self, a: Actor, action: str, target: str, detail: dict[str, Any], t: float) -> None:
        undone = self.db.one("SELECT * FROM activity WHERE id=?", (detail["activity"],)) if action == "undo" else None
        said, actor = changes.describe(action, detail, undone), changes.actor(a)
        act = said["kind"] == "smartshop.ask.created" and actor["type"] == "me"
        about = jload(undone["detail"], {}) if undone else detail
        self.notifier.enqueue(self.db.conn(), kind=said["kind"], object=said["object"],
                              summary=f"{target}: {said['summary']}" if said["summary"] else target, actor=actor,
                              needs="agent" if act else "info", priority="normal" if act else "low",
                              fetch=changes.fetch(said["object"], about), at=timewords.iso(t, self.tz))
        self.db.after(self.notifier.wake)

    def activity(self, limit: int = 60, before: int | None = None, start: str | None = None,
                 end: str | None = None) -> list[dict[str, Any]]:
        where, args = timewords.within(start, end, tz=self.tz, created="t")
        rows = self.db.q(f"SELECT * FROM activity WHERE {' AND '.join(['quiet IS NULL', '(? IS NULL OR id<?)', *where])} "
                         "ORDER BY id DESC LIMIT ?", (before, before, *args, max(1, min(200, limit))))
        return [{"id": r["id"], "at": iso(r["t"]), "who": r["who"], "via": r["via"], "action": r["action"],
                 "target": r["target"], "detail": jload(r["detail"], {}),
                 "can_undo": bool(r["undo"]) and not r["undone_at"], "undone": bool(r["undone_at"])} for r in rows]

    @together
    def undo(self, a: Actor, activity_id: int) -> dict[str, Any]:
        r = self.db.one("SELECT * FROM activity WHERE id=?", (activity_id,))
        if not r:
            raise NotFound("No such change.")
        if r["undone_at"]:
            raise Conflict("That change was already undone.")
        u = jload(r["undo"])
        if not u:
            raise Invalid("That change can't be undone.")
        op, i = u["op"], u.get("id")
        with self.db.tx():
            if op == "trash":
                self._set_trashed(u["table"], i, time.time())
            elif op == "restore":
                self._set_trashed(u["table"], i, None)
            elif op == "set":
                table = u["table"]
                assert table in ("products", "offers", "collections", "comparisons")
                cols = ", ".join(f"{k}=?" for k in u["fields"])
                self.db.x(f"UPDATE {table} SET {cols} WHERE id=?", (*u["fields"].values(), i))
            elif op == "unlink":
                self.db.x("DELETE FROM product_collections WHERE product_id=? AND collection_id=?", (i, u["collection"]))
            elif op == "link":
                self.db.x("INSERT OR IGNORE INTO product_collections VALUES(?,?,?)", (i, u["collection"], time.time()))
            elif op == "batch":
                for pid in u["products"]:
                    self._set_trashed("products", pid, time.time())
            self.db.x("UPDATE activity SET undone_at=? WHERE id=?", (time.time(), activity_id))
        self.log(a, "undo", r["target"], {"undid": r["action"], "activity": activity_id})
        self.publish({"type": "changed"})
        return {"ok": True, "undid": r["action"], "target": r["target"]}

    def _set_trashed(self, table: str, i: int, at: float | None) -> None:
        assert table in ("products", "offers", "collections", "comparisons")
        self.db.x(f"UPDATE {table} SET trashed_at=? WHERE id=?", (at, i))

    # ================================================================== collections

    def collection_row(self, ref: Any, trashed: bool = False) -> dict[str, Any]:
        ref_s = str(ref or "").strip()
        if not ref_s:
            raise Invalid("Say which collection.")
        cond = "" if trashed else " AND trashed_at IS NULL"
        row = None
        if ref_s.isdigit():
            row = self.db.one(f"SELECT * FROM collections WHERE id=?{cond}", (int(ref_s),))
        row = row or self.db.one(f"SELECT * FROM collections WHERE (slug=? OR lower(name)=?){cond}",
                                 (ref_s.lower(), ref_s.lower()))
        if not row:
            raise NotFound(f"No collection called {ref_s!r}.")
        return row

    def collections(self, start: str | None = None, end: str | None = None, by: str = "") -> list[dict[str, Any]]:
        where, args = timewords.within(start, end, by, self.tz)
        rows = self.db.q(f"SELECT * FROM collections WHERE {' AND '.join(['trashed_at IS NULL', *where])} "
                         "ORDER BY updated_at DESC", args)
        return [self.collection_out(r) for r in rows]

    def collection_out(self, c: dict[str, Any]) -> dict[str, Any]:
        pids = [r["product_id"] for r in self.db.q(
            "SELECT pc.product_id FROM product_collections pc JOIN products p ON p.id=pc.product_id "
            "WHERE pc.collection_id=? AND p.trashed_at IS NULL ORDER BY pc.added_at DESC", (c["id"],))]
        best = self._best_many(pids)
        covers = [r["image"] for r in self.db.q(
            f"SELECT image FROM products WHERE id IN ({','.join('?' * len(pids)) or 'NULL'}) AND image IS NOT NULL "
            "ORDER BY created_at DESC LIMIT 4", pids)]
        status = {s: 0 for s in STATUSES}
        for r in self.db.q(f"SELECT status, COUNT(*) n FROM products WHERE id IN ({','.join('?' * len(pids)) or 'NULL'}) "
                           "GROUP BY status", pids):
            status[r["status"]] = r["n"]
        working = self.db.val("SELECT COUNT(*) FROM asks WHERE collection_id=? AND status='working'", (c["id"],), 0)
        waiting = self.db.val("SELECT COUNT(*) FROM asks WHERE collection_id=? AND status='queued'", (c["id"],), 0)
        skip_ids = {r["id"] for r in self.db.q(
            f"SELECT id FROM products WHERE id IN ({','.join('?' * len(pids)) or 'NULL'}) AND status='skip'", pids)}
        basket = round(sum(b for p, b in best.items() if b is not None and p not in skip_ids), 2)
        return {"id": c["id"], "slug": c["slug"], "name": c["name"], "description": c["description"],
                "emoji": c["emoji"], "budget": c["budget"], "products": len(pids), "basket": basket,
                "priced": sum(1 for b in best.values() if b is not None), "status": status,
                "covers": [f"/api/v1/images/{h}.webp" for h in covers], "asks_working": working, "asks_waiting": waiting,
                "created_at": iso(c["created_at"]), "updated_at": iso(c["updated_at"])}

    @together
    def create_collection(self, a: Actor, name: str, description: str = "", emoji: str = "",
                          budget: Any = None) -> tuple[dict[str, Any], bool]:
        name = _clip(name, 80)
        if not name:
            raise Invalid("Give the collection a name.")
        old = self.db.one("SELECT * FROM collections WHERE lower(name)=? AND trashed_at IS NULL", (name.lower(),))
        if old:
            return self.collection_out(old), False
        base = slugify(name)
        slug, n = base, 2
        while self.db.one("SELECT 1 FROM collections WHERE slug=?", (slug,)):
            slug, n = f"{base}-{n}", n + 1
        t = time.time()
        cid = self.db.x("INSERT INTO collections(slug,name,description,emoji,budget,created_at,updated_at) "
                        "VALUES(?,?,?,?,?,?,?)", (slug, name, _clip(description, 500), _clip(emoji, 8),
                                                  _price(budget, "budget"), t, t)).lastrowid
        self.log(a, "collection.create", name, {"collection": cid}, {"op": "trash", "table": "collections", "id": cid})
        self.publish({"type": "collection", "id": cid})
        return self.collection_out(self.collection_row(cid)), True

    @together
    def update_collection(self, a: Actor, ref: Any, name: str | None = None, description: str | None = None,
                          emoji: str | None = None, budget: Any = "keep") -> dict[str, Any]:
        c = self.collection_row(ref)
        fields: dict[str, Any] = {}
        if name is not None and _clip(name, 80):
            fields["name"] = _clip(name, 80)
        if description is not None:
            fields["description"] = _clip(description, 500)
        if emoji is not None:
            fields["emoji"] = _clip(emoji, 8)
        if budget != "keep":
            fields["budget"] = _price(budget, "budget")
        if not fields:
            return self.collection_out(c)
        old = {k: c[k] for k in fields}
        fields["updated_at"] = time.time()
        self.db.x(f"UPDATE collections SET {', '.join(k + '=?' for k in fields)} WHERE id=?", (*fields.values(), c["id"]))
        self.log(a, "collection.update", c["name"], {"collection": c["id"], "fields": list(old)},
                 {"op": "set", "table": "collections", "id": c["id"], "fields": old})
        self.publish({"type": "collection", "id": c["id"]})
        return self.collection_out(self.collection_row(c["id"]))

    @together
    def trash_collection(self, a: Actor, ref: Any) -> dict[str, Any]:
        c = self.collection_row(ref)
        self.db.x("UPDATE collections SET trashed_at=? WHERE id=?", (time.time(), c["id"]))
        self.log(a, "collection.trash", c["name"], {"collection": c["id"]},
                 {"op": "restore", "table": "collections", "id": c["id"]})
        self.publish({"type": "collection", "id": c["id"]})
        return {"ok": True}

    def _touch_collections(self, cids: list[int]) -> None:
        if cids:
            self.db.x(f"UPDATE collections SET updated_at=? WHERE id IN ({','.join('?' * len(cids))})",
                      (time.time(), *cids))

    # ================================================================== products: reading

    def product_row(self, pid: Any, trashed: bool = False) -> dict[str, Any]:
        try:
            pid = int(pid)
        except (TypeError, ValueError) as e:
            raise Invalid("Products are referred to by their number (id).") from e
        row = self.db.one("SELECT * FROM products WHERE id=?" + ("" if trashed else " AND trashed_at IS NULL"), (pid,))
        if not row:
            raise NotFound(f"No product #{pid}.")
        return row

    def _offers_many(self, pids: list[int]) -> dict[int, list[dict[str, Any]]]:
        out: dict[int, list[dict[str, Any]]] = {p: [] for p in pids}
        if not pids:
            return out
        rows = self.db.q(f"SELECT * FROM offers WHERE product_id IN ({','.join('?' * len(pids))}) AND trashed_at IS NULL",
                         pids)
        prev = {}
        if rows:
            ids = [r["id"] for r in rows]
            for r in self.db.q(
                f"SELECT offer_id, price, at FROM prices WHERE offer_id IN ({','.join('?' * len(ids))}) ORDER BY at", ids):
                prev.setdefault(r["offer_id"], []).append(r)
        for r in rows:
            hist = prev.get(r["id"], [])
            changed = [h["price"] for h in hist]
            before = None
            if r["price"] is not None:
                for p in reversed(changed[:-1] if changed and changed[-1] == r["price"] else changed):
                    if p != r["price"]:
                        before = p
                        break
            out[r["product_id"]].append({
                "id": r["id"], "seller": r["seller"], "domain": r["domain"], "url": r["url"], "price": r["price"],
                "mrp": r["mrp"], "currency": r["currency"], "in_stock": None if r["in_stock"] is None else bool(r["in_stock"]),
                "delivery": r["delivery"], "note": r["note"], "checked_at": iso(r["checked_at"]),
                "checked_by": r["checked_by"], "check_error": r["check_error"], "previous_price": before,
                "low": min(changed) if changed else r["price"], "high": max(changed) if changed else r["price"],
            })
        for lst in out.values():
            lst.sort(key=lambda o: (o["price"] is None, o["in_stock"] is False, o["price"] or 0))
        return out

    @staticmethod
    def _best(offers: list[dict[str, Any]]) -> dict[str, Any] | None:
        priced = [o for o in offers if o["price"] is not None and o["in_stock"] is not False]
        return min(priced, key=lambda o: o["price"]) if priced else None

    def _best_many(self, pids: list[int]) -> dict[int, float | None]:
        offers = self._offers_many(pids)
        return {p: (b["price"] if (b := self._best(o)) else None) for p, o in offers.items()}

    def _collections_many(self, pids: list[int]) -> dict[int, list[dict[str, Any]]]:
        out: dict[int, list[dict[str, Any]]] = {p: [] for p in pids}
        if pids:
            for r in self.db.q(
                "SELECT pc.product_id, c.id, c.slug, c.name, c.emoji FROM product_collections pc JOIN collections c "
                f"ON c.id=pc.collection_id WHERE pc.product_id IN ({','.join('?' * len(pids))}) AND c.trashed_at IS NULL "
                "ORDER BY c.name", pids):
                out[r["product_id"]].append({"id": r["id"], "slug": r["slug"], "name": r["name"], "emoji": r["emoji"]})
        return out

    def products_out(self, rows: list[dict[str, Any]], full: bool = False) -> list[dict[str, Any]]:
        pids = [r["id"] for r in rows]
        offers, cols = self._offers_many(pids), self._collections_many(pids)
        asks = {}
        ask_ids = list({r["ask_id"] for r in rows if r["ask_id"]})
        if ask_ids:
            asks = {r["id"]: r for r in self.db.q(
                f"SELECT id, prompt, worker FROM asks WHERE id IN ({','.join('?' * len(ask_ids))})", ask_ids)}
        out = []
        for r in rows:
            o = offers[r["id"]]
            best = self._best(o)
            priced = [x["price"] for x in o if x["price"] is not None and x["in_stock"] is not False]
            p = {
                "id": r["id"], "name": r["name"], "brand": r["brand"], "category": r["category"], "summary": r["summary"],
                "why": r["why"], "notes": r["notes"], "specs": jload(r["specs"], []), "pros": jload(r["pros"], []),
                "cons": jload(r["cons"], []), "rating": r["rating"], "rating_count": r["rating_count"],
                "image": f"/api/v1/images/{r['image']}.webp" if r["image"] else None,
                "image_source": r["image_source"], "target_price": r["target_price"], "status": r["status"],
                "favorite": bool(r["favorite"]), "added_by": r["added_by"], "added_via": r["added_via"],
                "created_at": iso(r["created_at"]), "updated_at": iso(r["updated_at"]),
                "collections": cols[r["id"]], "offers": o,
                "best": {"price": best["price"], "seller": best["seller"], "offer": best["id"],
                         "currency": best["currency"]} if best else None,
                "stores": len(o), "spread": round(max(priced) - min(priced), 2) if len(priced) > 1 else 0,
                "deal": bool(best and r["target_price"] and best["price"] <= r["target_price"]),
                "ask": {"id": r["ask_id"], "prompt": _clip(asks[r["ask_id"]]["prompt"], 120),
                        "worker": asks[r["ask_id"]]["worker"]} if r["ask_id"] in asks else None,
            }
            if r["trashed_at"]:
                p["trashed_at"] = p["deleted_at"] = iso(r["trashed_at"])
            if full:
                ids = [x["id"] for x in o]
                hist: dict[int, list[Any]] = {i: [] for i in ids}
                if ids:
                    for h in self.db.q(f"SELECT offer_id, price, at, by FROM prices WHERE offer_id IN "
                                       f"({','.join('?' * len(ids))}) ORDER BY at", ids):
                        hist[h["offer_id"]].append({"price": h["price"], "at": iso(h["at"]), "by": h["by"]})
                for x in o:
                    x["history"] = hist[x["id"]][-120:]
            out.append(p)
        return out

    def product(self, pid: Any) -> dict[str, Any]:
        return self.products_out([self.product_row(pid)], full=True)[0]

    def products(self, collection: Any = None, q: str = "", status: str = "", category: str = "",
                 favorite: bool | None = None, sort: str = "new", limit: int = 500,
                 trashed: bool = False, start: str | None = None, end: str | None = None,
                 by: str = "") -> list[dict[str, Any]]:
        where, args = ["p.trashed_at IS " + ("NOT NULL" if trashed else "NULL")], []
        join = ""
        if collection not in (None, ""):
            c = self.collection_row(collection)
            join = "JOIN product_collections pc ON pc.product_id=p.id AND pc.collection_id=?"
            args.append(c["id"])
        if status:
            where.append("p.status=?")
            args.append(status)
        if category:
            where.append("lower(p.category)=?")
            args.append(category.lower())
        if favorite:
            where.append("p.favorite=1")
        for word in (q or "").lower().split()[:8]:
            where.append("(lower(p.name) LIKE ? OR lower(p.brand) LIKE ? OR lower(p.category) LIKE ? OR "
                         "lower(p.summary) LIKE ? OR lower(p.specs) LIKE ? OR EXISTS(SELECT 1 FROM offers o "
                         "WHERE o.product_id=p.id AND o.trashed_at IS NULL AND lower(o.seller) LIKE ?))")
            args += [f"%{word}%"] * 6
        conds, times = timewords.within(start, end, by, self.tz, "p.created_at", "p.updated_at")
        where, args = where + conds, args + times
        rows = self.db.q(f"SELECT p.* FROM products p {join} WHERE {' AND '.join(where)} "
                         f"ORDER BY p.{'trashed_at' if trashed else 'created_at'} DESC LIMIT ?",
                         (*args, max(1, min(2000, limit))))
        out = self.products_out(rows)
        inf = float("inf")
        if sort == "price":
            out.sort(key=lambda p: p["best"]["price"] if p["best"] else inf)
        elif sort == "price-desc":
            out.sort(key=lambda p: -(p["best"]["price"] if p["best"] else -1))
        elif sort == "spread":
            out.sort(key=lambda p: -p["spread"])
        elif sort == "rating":
            out.sort(key=lambda p: -(p["rating"] or 0))
        elif sort == "name":
            out.sort(key=lambda p: p["name"].lower())
        return out

    def categories(self) -> list[dict[str, Any]]:
        return self.db.q("SELECT category AS name, COUNT(*) AS products FROM products WHERE trashed_at IS NULL "
                         "AND category<>'' GROUP BY lower(category) ORDER BY products DESC, name")

    # ================================================================== pictures

    def save_image(self, raw: bytes) -> str:
        webp = fetcher.to_webp(raw)
        h = hashlib.sha256(webp).hexdigest()[:32]
        path = self.images / f"{h}.webp"
        if not path.exists():
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(webp)
            tmp.replace(path)
        return h

    def image_path(self, name: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}\.webp", name or ""):
            raise NotFound("No such picture.")
        p = self.images / name
        if not p.is_file():
            raise NotFound("No such picture.")
        return p

    def _picture(self, image_url: str = "", image_base64: str = "") -> tuple[str | None, str, str]:
        """(sha, source, warning). A picture that can't be fetched is a warning, never a failed add."""
        try:
            if image_base64:
                raw = base64.b64decode(image_base64.split(",", 1)[-1], validate=False)
                if len(raw) > fetcher.IMAGE_MAX:
                    raise Invalid("That picture is larger than 10 MB.")
                return self.save_image(raw), "upload", ""
            if image_url:
                return self.save_image(self.get_image(image_url.strip())), image_url.strip()[:1000], ""
        except Invalid as e:
            return None, image_url[:1000] if image_url else "", f"Picture not saved: {e.detail}"
        return None, "", ""

    # ================================================================== products: writing

    def add_product(self, a: Actor, name: str, collections: list[Any] | None = None, *, brand: str = "",
                    category: str = "", summary: str = "", why: str = "", notes: str = "", specs: Any = None,
                    pros: Any = None, cons: Any = None, rating: Any = None, rating_count: Any = None,
                    image_url: str = "", image_base64: str = "", offers: list[dict[str, Any]] | None = None,
                    target_price: Any = None, status: str = "idea", ask_id: int | None = None,
                    read_links: bool = False) -> dict[str, Any]:
        """Add a card, or merge into the card with the same name (offers and collections are added, empty
        fields filled). Returns {product, merged, warnings}."""
        warnings: list[str] = []
        ask = self._ask_for_write(ask_id) if ask_id else None
        offers = list(offers or [])[:20]
        if read_links and offers:
            first = offers[0]
            try:
                got = self.read_link(first.get("url", ""))
                name = name or got.get("name", "")
                brand = brand or got.get("brand", "")
                summary = summary or _clip(got.get("description"), 300)
                image_url = image_url or got.get("image_url", "")
                specs = specs or got.get("specs")
                if rating is None and got.get("rating"):
                    rating, rating_count = got.get("rating"), got.get("rating_count")
                for k in ("price", "mrp", "in_stock", "currency"):
                    if first.get(k) in (None, "") and got.get(k) not in (None, ""):
                        first[k] = got[k]
                first["_checked"] = True
            except Invalid as e:
                warnings.append(f"Couldn't read {fetcher.domain_of(first.get('url', ''))}: {e.detail}")
        name = _clip(name, 200)
        if not name:
            raise Invalid("A product needs a name (exact model and variant).")
        if status not in STATUSES:
            raise Invalid(f"status must be one of {', '.join(STATUSES)}.")
        cids: list[int] = []
        for ref in collections or ([ask["collection_id"]] if ask and ask["collection_id"] else []):
            try:
                cids.append(self.collection_row(ref)["id"])
            except NotFound:
                cids.append(self.create_collection(a, str(ref))[0]["id"])
        t = time.time()
        existing = self.db.one("SELECT * FROM products WHERE norm=? AND trashed_at IS NULL ORDER BY id LIMIT 1",
                               (norm(name),))
        with self.db.tx():
            if existing:
                pid, merged = existing["id"], True
                fill = {"brand": _clip(brand, 80), "category": _clip(category, 60), "summary": _clip(summary, 300),
                        "why": _clip(why, 1200), "specs": jdump(_specs(specs)) if _specs(specs) else "",
                        "pros": jdump(_list(pros)) if _list(pros) else "", "cons": jdump(_list(cons)) if _list(cons) else ""}
                sets = {k: v for k, v in fill.items() if v and existing[k] in ("", "[]")}
                if rating is not None and existing["rating"] is None:
                    sets["rating"], sets["rating_count"] = _price(rating, "rating"), _int(rating_count)
                if sets:
                    sets["updated_at"] = t
                    self.db.x(f"UPDATE products SET {', '.join(k + '=?' for k in sets)} WHERE id=?",
                              (*sets.values(), pid))
            else:
                merged = False
                pid = self.db.x(
                    "INSERT INTO products(name,norm,brand,category,summary,why,notes,specs,pros,cons,rating,rating_count,"
                    "target_price,status,ask_id,added_by,added_via,created_at,updated_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (name, norm(name), _clip(brand, 80), _clip(category, 60), _clip(summary, 300), _clip(why, 1200),
                     _clip(notes, 4000), jdump(_specs(specs)), jdump(_list(pros)), jdump(_list(cons)),
                     _price(rating, "rating"), _int(rating_count), _price(target_price, "target_price"), status,
                     ask["id"] if ask else None, a.who[:80], a.via, t, t)).lastrowid
            for cid in cids:
                self.db.x("INSERT OR IGNORE INTO product_collections VALUES(?,?,?)", (pid, cid, t))
            self._touch_collections(cids)
        if not (existing and existing["image"]) and (image_url or image_base64):
            sha, src, warn = self._picture(image_url, image_base64)
            if sha:
                self.db.x("UPDATE products SET image=?, image_source=? WHERE id=?", (sha, src, pid))
            if warn:
                warnings.append(warn)
        added_offers = []
        with self.db.tx():
            for o in offers:
                try:
                    added_offers.append(self._upsert_offer(a, pid, o, log=False)["id"])
                except Invalid as e:
                    warnings.append(f"Offer skipped: {e.detail}")
            p = self.product(pid)
            self.log(a, "product.merge" if merged else "product.add", p["name"],
                     {"product": pid, "offers": len(added_offers), "collections": cids, "ask": ask_id},
                     None if merged else {"op": "trash", "table": "products", "id": pid})
        if ask:
            self._renew(ask["id"])
        self.publish({"type": "product", "id": pid, "new": not merged, "collections": cids, "ask": ask_id})
        return {"product": p, "merged": merged, "warnings": warnings}

    @together
    def update_product(self, a: Actor, pid: Any, **fields: Any) -> dict[str, Any]:
        p = self.product_row(pid)
        sets: dict[str, Any] = {}
        for k, v in fields.items():
            if v is None:
                continue
            if k == "name":
                if not _clip(v, 200):
                    raise Invalid("The name can't be empty.")
                sets["name"], sets["norm"] = _clip(v, 200), norm(v)
            elif k in ("brand", "category"):
                sets[k] = _clip(v, 80)
            elif k in ("summary",):
                sets[k] = _clip(v, 300)
            elif k in ("why",):
                sets[k] = _clip(v, 1200)
            elif k == "notes":
                sets[k] = str(v)[:4000]
            elif k == "specs":
                sets[k] = jdump(_specs(v))
            elif k in ("pros", "cons"):
                sets[k] = jdump(_list(v))
            elif k in ("rating", "target_price"):
                sets[k] = _price(v, k) if v != "" else None
            elif k == "status":
                if v not in STATUSES:
                    raise Invalid(f"status must be one of {', '.join(STATUSES)}.")
                sets[k] = v
            elif k == "favorite":
                sets[k] = 1 if v else 0
        if not sets:
            return self.product(p["id"])
        old = {k: p[k] for k in sets}
        sets["updated_at"] = time.time()
        self.db.x(f"UPDATE products SET {', '.join(k + '=?' for k in sets)} WHERE id=?", (*sets.values(), p["id"]))
        quiet = set(sets) <= {"favorite", "updated_at"}
        if not quiet:
            self.log(a, "product.update", p["name"], {"product": p["id"], "fields": [k for k in old if k != "norm"]},
                     {"op": "set", "table": "products", "id": p["id"], "fields": old})
        elif old["favorite"] != sets["favorite"]:
            self.log(a, "product.update", p["name"], {"product": p["id"], "fields": ["favorite"]}, quiet=True)
        self.publish({"type": "product", "id": p["id"]})
        return self.product(p["id"])

    def set_picture(self, a: Actor, pid: Any, image_url: str = "", image_base64: str = "") -> dict[str, Any]:
        p = self.product_row(pid)
        if not (image_url or image_base64):
            raise Invalid("Send image_url or image_base64.")
        try:
            if image_base64:
                raw = base64.b64decode(image_base64.split(",", 1)[-1])
                sha, src = self.save_image(raw), "upload"
            else:
                sha, src = self.save_image(self.get_image(image_url.strip())), image_url.strip()[:1000]
        except (ValueError, TypeError) as e:
            raise Invalid("That isn't valid base64.") from e
        with self.db.tx():
            self.db.x("UPDATE products SET image=?, image_source=?, updated_at=? WHERE id=?",
                      (sha, src, time.time(), p["id"]))
            self.log(a, "product.picture", p["name"], {"product": p["id"]},
                     {"op": "set", "table": "products", "id": p["id"],
                      "fields": {"image": p["image"], "image_source": p["image_source"]}})
        self.publish({"type": "product", "id": p["id"]})
        return self.product(p["id"])

    @together
    def trash_product(self, a: Actor, pid: Any) -> dict[str, Any]:
        p = self.product_row(pid)
        self.db.x("UPDATE products SET trashed_at=? WHERE id=?", (time.time(), p["id"]))
        self.log(a, "product.trash", p["name"], {"product": p["id"]}, {"op": "restore", "table": "products", "id": p["id"]})
        self.publish({"type": "product", "id": p["id"], "gone": True})
        return {"ok": True}

    @together
    def restore_product(self, a: Actor, pid: Any) -> dict[str, Any]:
        p = self.product_row(pid, trashed=True)
        self.db.x("UPDATE products SET trashed_at=NULL WHERE id=?", (p["id"],))
        self.log(a, "product.restore", p["name"], {"product": p["id"]}, {"op": "trash", "table": "products", "id": p["id"]})
        self.publish({"type": "product", "id": p["id"]})
        return self.product(p["id"])

    @together
    def link(self, a: Actor, pid: Any, collection: Any, on: bool = True) -> dict[str, Any]:
        p = self.product_row(pid)
        try:
            c = self.collection_row(collection)
        except NotFound:
            if not on:
                raise
            c = self.collection_row(self.create_collection(a, str(collection))[0]["id"])
        if on:
            n = self.db.x("INSERT OR IGNORE INTO product_collections VALUES(?,?,?)", (p["id"], c["id"], time.time())).rowcount
            if n:
                self._touch_collections([c["id"]])
                self.log(a, "product.collect", p["name"], {"product": p["id"], "collection": c["name"]},
                         {"op": "unlink", "id": p["id"], "collection": c["id"]})
        else:
            n = self.db.x("DELETE FROM product_collections WHERE product_id=? AND collection_id=?", (p["id"], c["id"])).rowcount
            if n:
                self.log(a, "product.uncollect", p["name"], {"product": p["id"], "collection": c["name"]},
                         {"op": "link", "id": p["id"], "collection": c["id"]})
        self.publish({"type": "product", "id": p["id"], "collections": [c["id"]]})
        return self.product(p["id"])

    # ================================================================== offers

    def offer_row(self, oid: Any) -> dict[str, Any]:
        row = self.db.one("SELECT * FROM offers WHERE id=? AND trashed_at IS NULL", (int(oid),))
        if not row:
            raise NotFound(f"No offer #{oid}.")
        return row

    def _record(self, oid: int, price: float | None, by: str, at: float) -> None:
        if price is None:
            return
        last = self.db.one("SELECT price FROM prices WHERE offer_id=? ORDER BY at DESC LIMIT 1", (oid,))
        if not last or last["price"] != price:
            self.db.x("INSERT INTO prices(offer_id,price,at,by) VALUES(?,?,?,?)", (oid, price, at, by[:80]))
            self.db.x("DELETE FROM prices WHERE offer_id=? AND rowid NOT IN (SELECT rowid FROM prices WHERE offer_id=? "
                      "ORDER BY at DESC LIMIT 500)", (oid, oid))

    def _upsert_offer(self, a: Actor, pid: int, o: dict[str, Any], log: bool = True) -> dict[str, Any]:
        url = fetcher.clean_url(str(o.get("url") or ""))
        price = _price(o.get("price"))
        mrp = _price(o.get("mrp"), "mrp")
        stock = o.get("in_stock")
        stock = None if stock is None or stock == "" else (1 if stock in (True, 1, "1", "true", "yes", "in_stock") else 0)
        cur = (str(o.get("currency") or "") or self.currency).upper()[:3]
        given = _clip(o.get("seller"), 60)
        seller = given or fetcher.seller_for(url)
        t = time.time()
        by = "SmartShop" if o.get("_checked") else a.who
        row = self.db.one("SELECT * FROM offers WHERE product_id=? AND url=? AND trashed_at IS NULL", (pid, url))
        if row:
            seller = given or row["seller"]
            sets: dict[str, Any] = {"seller": seller}
            if price is not None:
                sets.update(price=price, checked_at=t, checked_by=by[:80], check_error="")
            for k, v in (("mrp", mrp), ("in_stock", stock), ("delivery", _clip(o.get("delivery"), 120)),
                         ("note", _clip(o.get("note"), 300))):
                if v not in (None, ""):
                    sets[k] = v
            old = {k: row[k] for k in sets}
            self.db.x(f"UPDATE offers SET {', '.join(k + '=?' for k in sets)} WHERE id=?", (*sets.values(), row["id"]))
            self._record(row["id"], price, by, t)
            if log and price is not None and price != row["price"]:
                self.log(a, "offer.price", f"{seller}: {self._pname(pid)}",
                         {"product": pid, "offer": row["id"], "from": row["price"], "to": price},
                         {"op": "set", "table": "offers", "id": row["id"], "fields": old})
            elif log:
                self._offer_touched(a, row, sets)
            return {"id": row["id"], "new": False}
        if self.db.val("SELECT COUNT(*) FROM offers WHERE product_id=? AND trashed_at IS NULL", (pid,), 0) >= 30:
            raise Invalid("A product can have at most 30 offers.")
        oid = self.db.x(
            "INSERT INTO offers(product_id,seller,domain,url,price,mrp,currency,in_stock,delivery,note,checked_at,"
            "checked_by,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (pid, seller, fetcher.domain_of(url), url, price, mrp, cur, stock, _clip(o.get("delivery"), 120),
             _clip(o.get("note"), 300), t if price is not None else None, by[:80] if price is not None else "", t)).lastrowid
        self._record(oid, price, by, t)
        if log:
            self.log(a, "offer.add", f"{seller}: {self._pname(pid)}", {"product": pid, "offer": oid, "price": price},
                     {"op": "trash", "table": "offers", "id": oid})
        return {"id": oid, "new": True}

    def _offer_touched(self, a: Actor, row: dict[str, Any], sets: dict[str, Any]) -> None:
        """Stock, delivery and the like: too small for the activity list, but `changes` has them."""
        fields = [k for k in ("price", "seller", "mrp", "in_stock", "delivery", "note") if k in sets and sets[k] != row[k]]
        if fields:
            self.log(a, "offer.update", f"{sets.get('seller', row['seller'])}: {self._pname(row['product_id'])}",
                     {"product": row["product_id"], "offer": row["id"], "fields": fields}, quiet=True)

    def _pname(self, pid: int) -> str:
        return self.db.val("SELECT name FROM products WHERE id=?", (pid,), "")

    def add_offer(self, a: Actor, pid: Any, url: str, seller: str = "", price: Any = None, mrp: Any = None,
                  in_stock: Any = None, delivery: str = "", note: str = "", currency: str = "",
                  read_link: bool = False, ask_id: int | None = None) -> dict[str, Any]:
        p = self.product_row(pid)
        if ask_id:
            self._ask_for_write(ask_id)
        o = {"url": url, "seller": seller, "price": price, "mrp": mrp, "in_stock": in_stock, "delivery": delivery,
             "note": note, "currency": currency}
        warning = ""
        if read_link and price in (None, ""):
            try:
                got = self.read_link(url)
                for k in ("price", "mrp", "in_stock", "currency"):
                    if o.get(k) in (None, "") and got.get(k) not in (None, ""):
                        o[k] = got[k]
                o["_checked"] = True
            except Invalid as e:
                warning = f"Couldn't read the page: {e.detail}"
        with self.db.tx():
            res = self._upsert_offer(a, p["id"], o)
            self.db.x("UPDATE products SET updated_at=? WHERE id=?", (time.time(), p["id"]))
        if ask_id:
            self._renew(ask_id)
        self.publish({"type": "product", "id": p["id"]})
        return {"product": self.product(p["id"]), "offer": res["id"], "new": res["new"], "warning": warning}

    @together
    def update_offer(self, a: Actor, oid: Any, **fields: Any) -> dict[str, Any]:
        row = self.offer_row(oid)
        o = {"url": row["url"], **{k: v for k, v in fields.items() if v is not None}}
        if "url" in fields and fields["url"] and fetcher.clean_url(fields["url"]) != row["url"]:
            raise Invalid("To change the link, add a new offer and remove this one.")
        self._upsert_offer(a, row["product_id"], o)
        self.publish({"type": "product", "id": row["product_id"]})
        return self.product(row["product_id"])

    @together
    def remove_offer(self, a: Actor, oid: Any) -> dict[str, Any]:
        row = self.offer_row(oid)
        self.db.x("UPDATE offers SET trashed_at=? WHERE id=?", (time.time(), row["id"]))
        self.log(a, "offer.remove", f"{row['seller']}: {self._pname(row['product_id'])}",
                 {"product": row["product_id"], "offer": row["id"]}, {"op": "restore", "table": "offers", "id": row["id"]})
        self.publish({"type": "product", "id": row["product_id"]})
        return self.product(row["product_id"])

    def check_offer(self, a: Actor, oid: Any) -> dict[str, Any]:
        """Re-read one store page now. Never throws for a store that refuses; the reason is kept on the offer."""
        row = self.offer_row(oid)
        t = time.time()
        try:
            got = self.read_link(row["url"])
        except Invalid as e:
            self.db.x("UPDATE offers SET check_error=?, auto_checked_at=? WHERE id=?", (e.detail[:200], t, row["id"]))
            self.publish({"type": "product", "id": row["product_id"]})
            return {"ok": False, "error": e.detail, "product": self.product(row["product_id"])}
        price = got.get("price")
        sets = {"auto_checked_at": t, "check_error": "" if price else "The page didn't show a price."}
        if price:
            sets.update(price=price, checked_at=t, checked_by="SmartShop")
            if got.get("mrp"):
                sets["mrp"] = got["mrp"]
        if got.get("in_stock") is not None:
            sets["in_stock"] = got["in_stock"]
        with self.db.tx():
            self.db.x(f"UPDATE offers SET {', '.join(k + '=?' for k in sets)} WHERE id=?", (*sets.values(), row["id"]))
            self._record(row["id"], price, "SmartShop", t)
            if price and row["price"] and price != row["price"]:
                self.log(a, "offer.price", f"{row['seller']}: {self._pname(row['product_id'])}",
                         {"product": row["product_id"], "offer": row["id"], "from": row["price"], "to": price})
            else:
                self._offer_touched(a, row, sets)
        self.publish({"type": "product", "id": row["product_id"]})
        return {"ok": bool(price), "price": price, "error": sets["check_error"], "product": self.product(row["product_id"])}

    def due_offers(self, hours: float, limit: int = 6) -> list[int]:
        cutoff = time.time() - hours * 3600
        return [r["id"] for r in self.db.q(
            "SELECT o.id FROM offers o JOIN products p ON p.id=o.product_id WHERE o.trashed_at IS NULL AND "
            "p.trashed_at IS NULL AND p.status NOT IN ('bought','skip') AND COALESCE(o.auto_checked_at,0) < ? AND "
            "COALESCE(o.checked_at,0) < ? ORDER BY COALESCE(o.auto_checked_at,0) LIMIT ?", (cutoff, cutoff, limit))]

    def preview_link(self, url: str) -> dict[str, Any]:
        got = self.read_link(url)
        same = self.db.one("SELECT p.id, p.name FROM offers o JOIN products p ON p.id=o.product_id WHERE o.url=? AND "
                           "o.trashed_at IS NULL AND p.trashed_at IS NULL", (got["url"],))
        if not same and got.get("name"):
            same = self.db.one("SELECT id, name FROM products WHERE norm=? AND trashed_at IS NULL", (norm(got["name"]),))
        got["existing"] = same
        return got

    # ================================================================== asks (requests for agents)

    def ask_row(self, aid: Any) -> dict[str, Any]:
        row = self.db.one("SELECT * FROM asks WHERE id=?", (int(aid),))
        if not row:
            raise NotFound(f"No ask #{aid}.")
        return row

    def ask_out(self, r: dict[str, Any], products: bool = False) -> dict[str, Any]:
        c = self.db.one("SELECT id, slug, name, emoji FROM collections WHERE id=?", (r["collection_id"],)) \
            if r["collection_id"] else None
        out = {"id": r["id"], "prompt": r["prompt"], "collection": c, "budget": r["budget"], "agent": r["agent"],
               "status": r["status"], "worker": r["worker"], "notes": jload(r["notes"], []), "summary": r["summary"],
               "created_by": r["created_by"], "created_at": iso(r["created_at"]), "started_at": iso(r["started_at"]),
               "finished_at": iso(r["finished_at"]),
               "updated_at": iso(max(r[k] or 0 for k in ("updated_at", "started_at", "finished_at", "created_at"))),
               "products": self.db.val("SELECT COUNT(*) FROM products WHERE ask_id=? AND trashed_at IS NULL", (r["id"],), 0)}
        if products:
            out["items"] = self.products_out(self.db.q(
                "SELECT * FROM products WHERE ask_id=? AND trashed_at IS NULL ORDER BY created_at", (r["id"],)))
        return out

    def asks(self, status: str = "", limit: int = 50, start: str | None = None, end: str | None = None,
             by: str = "") -> list[dict[str, Any]]:
        where, args = timewords.within(start, end, by, self.tz, updated=ASK_UPDATED)
        if status == "open":
            where.append("status IN ('queued','working')")
        elif status:
            where, args = [*where, "status=?"], [*args, status]
        rows = self.db.q(f"SELECT * FROM asks {'WHERE ' + ' AND '.join(where) if where else ''} ORDER BY id DESC LIMIT ?",
                         (*args, limit))
        return [self.ask_out(r) for r in rows]

    @together
    def create_ask(self, a: Actor, prompt: str, collection: Any = None, budget: Any = None,
                   agent: str = "") -> dict[str, Any]:
        prompt = str(prompt or "").strip()[:4000]
        if len(prompt) < 4:
            raise Invalid("Say what you're looking for.")
        cid = None
        if collection not in (None, ""):
            try:
                cid = self.collection_row(collection)["id"]
            except NotFound:
                cid = self.create_collection(a, str(collection))[0]["id"]
        t = time.time()
        aid = self.db.x("INSERT INTO asks(prompt,collection_id,budget,agent,created_by,created_at,updated_at) "
                        "VALUES(?,?,?,?,?,?,?)", (prompt, cid, _price(budget, "budget"), _clip(agent, 30).lower(),
                                                  a.who[:80], t, t)).lastrowid
        self.log(a, "ask.create", _clip(prompt, 120), {"ask": aid})
        self.publish({"type": "ask", "id": aid, "status": "queued"})
        return self.ask_out(self.ask_row(aid))

    @together
    def claim_ask(self, a: Actor, worker: str, agent: str = "", ask_id: int | None = None) -> dict[str, Any] | None:
        """Give the oldest waiting ask (that wants this agent or any agent) to a worker, with a lease."""
        self.sweep_asks()
        agent = (agent or "").strip().lower()
        with self.db.tx():
            if ask_id:
                row = self.db.one("SELECT * FROM asks WHERE id=? AND status='queued'", (ask_id,))
            else:
                row = self.db.one("SELECT * FROM asks WHERE status='queued' AND (agent='' OR agent=?) "
                                  "ORDER BY id LIMIT 1", (agent,))
            if not row:
                return None
            t = time.time()
            self.db.x("UPDATE asks SET status='working', worker=?, lease_until=?, started_at=? WHERE id=?",
                      (_clip(worker, 80) or a.who[:80], t + self.lease, t, row["id"]))
        self._note(row["id"], f"Picked up by {_clip(worker, 80) or a.who}.")
        self.log(a, "ask.claim", _clip(row["prompt"], 120), {"ask": row["id"], "worker": worker})
        self.publish({"type": "ask", "id": row["id"], "status": "working"})
        return self.ask_out(self.ask_row(row["id"]), products=True)

    def _ask_for_write(self, aid: Any) -> dict[str, Any]:
        r = self.ask_row(aid)
        if r["status"] == "cancelled":
            raise Conflict("The user cancelled this ask; stop working on it.")
        return r

    def _renew(self, aid: int) -> None:
        self.db.x("UPDATE asks SET lease_until=? WHERE id=? AND status='working'", (time.time() + self.lease, aid))

    def _note(self, aid: int, text: str) -> None:
        r = self.ask_row(aid)
        notes = jload(r["notes"], [])
        notes.append({"at": iso(time.time()), "text": _clip(text, 500)})
        self.db.x("UPDATE asks SET notes=?, updated_at=? WHERE id=?", (jdump(notes[-200:]), time.time(), aid))

    @together
    def ask_note(self, a: Actor, aid: Any, text: str) -> dict[str, Any]:
        r = self._ask_for_write(aid)
        if not _clip(text, 500):
            raise Invalid("The note is empty.")
        self._note(r["id"], text)
        self._renew(r["id"])
        self.publish({"type": "ask", "id": r["id"], "status": r["status"]})
        return {"ok": True, "status": r["status"]}

    @together
    def finish_ask(self, a: Actor, aid: Any, summary: str, failed: bool = False) -> dict[str, Any]:
        r = self._ask_for_write(aid)
        if r["status"] in ("done", "failed"):
            return self.ask_out(r)
        status = "failed" if failed else "done"
        t = time.time()
        self.db.x("UPDATE asks SET status=?, summary=?, finished_at=?, updated_at=?, lease_until=NULL, "
                  "worker=COALESCE(NULLIF(worker,''),?) WHERE id=?",
                  (status, str(summary or "")[:4000], t, t, a.who[:80], r["id"]))
        self.log(a, f"ask.{status}", _clip(r["prompt"], 120), {"ask": r["id"]})
        self.publish({"type": "ask", "id": r["id"], "status": status})
        return self.ask_out(self.ask_row(r["id"]))

    @together
    def cancel_ask(self, a: Actor, aid: Any) -> dict[str, Any]:
        r = self.ask_row(aid)
        if r["status"] in ("queued", "working"):
            t = time.time()
            self.db.x("UPDATE asks SET status='cancelled', finished_at=?, updated_at=?, lease_until=NULL WHERE id=?",
                      (t, t, r["id"]))
            self.log(a, "ask.cancel", _clip(r["prompt"], 120), {"ask": r["id"]})
            self.publish({"type": "ask", "id": r["id"], "status": "cancelled"})
        return self.ask_out(self.ask_row(r["id"]))

    @together
    def retry_ask(self, a: Actor, aid: Any) -> dict[str, Any]:
        r = self.ask_row(aid)
        if r["status"] in ("queued", "working"):
            raise Conflict("That ask is still open.")
        self.db.x("UPDATE asks SET status='queued', worker='', lease_until=NULL, started_at=NULL, finished_at=NULL, "
                  "summary='' WHERE id=?", (r["id"],))
        self._note(r["id"], f"Asked again by {a.who}.")
        self.log(a, "ask.retry", _clip(r["prompt"], 120), {"ask": r["id"]})
        self.publish({"type": "ask", "id": r["id"], "status": "queued"})
        return self.ask_out(self.ask_row(r["id"]))

    @together
    def sweep_asks(self) -> int:
        n = 0
        for r in self.db.q("SELECT id, prompt, worker FROM asks WHERE status='working' AND lease_until < ?", (time.time(),)):
            self.db.x("UPDATE asks SET status='queued', worker='', lease_until=NULL WHERE id=?", (r["id"],))
            self._note(r["id"], f"{r['worker'] or 'The agent'} went quiet, so the ask went back to the queue.")
            self.log(SYSTEM, "ask.release", _clip(r["prompt"], 120), {"ask": r["id"]}, quiet=True)
            self.publish({"type": "ask", "id": r["id"], "status": "queued"})
            n += 1
        return n

    # ================================================================== comparisons

    def comparison_row(self, ref: Any) -> dict[str, Any]:
        row = self.db.one("SELECT * FROM comparisons WHERE id=? AND trashed_at IS NULL", (int(ref),))
        if not row:
            raise NotFound(f"No comparison #{ref}.")
        return row

    def _pids(self, products: list[Any]) -> list[int]:
        ids: list[int] = []
        for x in products or []:
            pid = self.product_row(x)["id"]
            if pid not in ids:
                ids.append(pid)
        if len(ids) < 2:
            raise Invalid("Compare at least two products.")
        if len(ids) > MAX_COMPARE:
            raise Invalid(f"Compare at most {MAX_COMPARE} products at once.")
        return ids

    def compare(self, products: list[Any]) -> dict[str, Any]:
        """Products side by side: offers, best prices, and a spec table lined up by spec name."""
        ids = [int(p) for p in products if str(p).isdigit()]
        rows = {r["id"]: r for r in self.db.q(
            f"SELECT * FROM products WHERE id IN ({','.join('?' * len(ids)) or 'NULL'}) AND trashed_at IS NULL", ids)}
        items = self.products_out([rows[i] for i in ids if i in rows])
        keys: list[str] = []
        label: dict[str, str] = {}
        for p in items:
            for k, _ in p["specs"]:
                n = norm(k)
                if n not in label:
                    label[n] = k
                    keys.append(n)
        table = []
        for n in keys:
            vals = [next((v for k, v in p["specs"] if norm(k) == n), "") for p in items]
            present = [norm(v) for v in vals if v]
            table.append({"key": label[n], "values": vals, "differs": len(set(present)) > 1 or len(present) < len(vals)})
        prices = [p["best"]["price"] for p in items if p["best"]]
        cheapest = min(prices) if prices else None
        best_rated = max((p["rating"] or 0 for p in items), default=0) or None
        return {"items": items, "specs": table, "cheapest": cheapest, "best_rated": best_rated,
                "sellers": sorted({o["seller"] for p in items for o in p["offers"]})}

    def comparison_out(self, r: dict[str, Any], view: bool = False) -> dict[str, Any]:
        ids = jload(r["products"], [])
        live = [i for i in ids if self.db.one("SELECT 1 FROM products WHERE id=? AND trashed_at IS NULL", (i,))]
        out = {"id": r["id"], "name": r["name"], "products": live, "verdict": r["verdict"], "verdict_by": r["verdict_by"],
               "verdict_at": iso(r["verdict_at"]), "created_by": r["created_by"], "created_at": iso(r["created_at"]),
               "updated_at": iso(r["updated_at"]),
               "collection": self.db.one("SELECT id, slug, name FROM collections WHERE id=?", (r["collection_id"],))
               if r["collection_id"] else None}
        if view:
            out["view"] = self.compare(live)
        else:
            out["images"] = [p["image"] for p in self.products_out(self.db.q(
                f"SELECT * FROM products WHERE id IN ({','.join('?' * len(live)) or 'NULL'})", live)) if p["image"]][:4]
        return out

    def comparisons(self, start: str | None = None, end: str | None = None, by: str = "") -> list[dict[str, Any]]:
        where, args = timewords.within(start, end, by, self.tz)
        return [self.comparison_out(r) for r in
                self.db.q(f"SELECT * FROM comparisons WHERE {' AND '.join(['trashed_at IS NULL', *where])} "
                          "ORDER BY updated_at DESC", args)]

    @together
    def create_comparison(self, a: Actor, name: str, products: list[Any], collection: Any = None,
                          verdict: str = "") -> dict[str, Any]:
        ids = self._pids(products)
        cid = self.collection_row(collection)["id"] if collection not in (None, "") else None
        name = _clip(name, 100) or " vs ".join(self.product_row(i)["name"].split(" ")[0] for i in ids[:3])
        t = time.time()
        rid = self.db.x("INSERT INTO comparisons(name,collection_id,products,verdict,verdict_by,verdict_at,created_by,"
                        "created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                        (name, cid, jdump(ids), str(verdict or "")[:6000], a.who[:80] if verdict else "",
                         t if verdict else None, a.who[:80], t, t)).lastrowid
        self.log(a, "comparison.create", name, {"comparison": rid}, {"op": "trash", "table": "comparisons", "id": rid})
        self.publish({"type": "comparison", "id": rid})
        return self.comparison_out(self.comparison_row(rid), view=True)

    @together
    def update_comparison(self, a: Actor, ref: Any, name: str | None = None, products: list[Any] | None = None,
                          verdict: str | None = None) -> dict[str, Any]:
        r = self.comparison_row(ref)
        sets: dict[str, Any] = {}
        if name is not None and _clip(name, 100):
            sets["name"] = _clip(name, 100)
        if products is not None:
            sets["products"] = jdump(self._pids(products))
        if verdict is not None:
            sets.update(verdict=str(verdict)[:6000], verdict_by=a.who[:80], verdict_at=time.time())
        if sets:
            old = {k: r[k] for k in sets}
            sets["updated_at"] = time.time()
            self.db.x(f"UPDATE comparisons SET {', '.join(k + '=?' for k in sets)} WHERE id=?", (*sets.values(), r["id"]))
            self.log(a, "comparison.update", sets.get("name", r["name"]), {"comparison": r["id"], "fields": list(old)},
                     {"op": "set", "table": "comparisons", "id": r["id"], "fields": old})
            self.publish({"type": "comparison", "id": r["id"]})
        return self.comparison_out(self.comparison_row(r["id"]), view=True)

    @together
    def trash_comparison(self, a: Actor, ref: Any) -> dict[str, Any]:
        r = self.comparison_row(ref)
        self.db.x("UPDATE comparisons SET trashed_at=? WHERE id=?", (time.time(), r["id"]))
        self.log(a, "comparison.trash", r["name"], {"comparison": r["id"]},
                 {"op": "restore", "table": "comparisons", "id": r["id"]})
        self.publish({"type": "comparison", "id": r["id"]})
        return {"ok": True}

    # ================================================================== overview

    def overview(self) -> dict[str, Any]:
        drops = []
        for r in self.db.q(
            "SELECT o.id, o.product_id FROM offers o JOIN products p ON p.id=o.product_id WHERE o.trashed_at IS NULL "
            "AND p.trashed_at IS NULL AND o.price IS NOT NULL AND EXISTS(SELECT 1 FROM prices x WHERE x.offer_id=o.id "
            "AND x.price > o.price) ORDER BY o.checked_at DESC LIMIT 40"):
            drops.append(r["product_id"])
        drops = list(dict.fromkeys(drops))
        drop_items = []
        for p in self.products_out(self.db.q(
                f"SELECT * FROM products WHERE id IN ({','.join('?' * len(drops)) or 'NULL'})", drops)):
            b = p["best"] and next(o for o in p["offers"] if o["id"] == p["best"]["offer"])
            if b and b["previous_price"] and b["previous_price"] > b["price"]:
                drop_items.append(p)
        return {
            "collections": self.collections(),
            "asks": self.asks("open", 20),
            "recent_asks": self.asks("", 6),
            "drops": drop_items[:12],
            "deals": [p for p in self.products(sort="new", limit=400) if p["deal"]][:12],
            "counts": {"products": self.db.val("SELECT COUNT(*) FROM products WHERE trashed_at IS NULL", (), 0),
                       "offers": self.db.val("SELECT COUNT(*) FROM offers o JOIN products p ON p.id=o.product_id "
                                             "WHERE o.trashed_at IS NULL AND p.trashed_at IS NULL", (), 0),
                       "stores": self.db.val("SELECT COUNT(DISTINCT seller) FROM offers WHERE trashed_at IS NULL", (), 0),
                       "comparisons": self.db.val("SELECT COUNT(*) FROM comparisons WHERE trashed_at IS NULL", (), 0)},
            "currency": self.currency,
        }


def _int(v: Any) -> int | None:
    try:
        return int(float(v)) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


__all__ = ["Shop", "SYSTEM", "STATUSES", "slugify", "norm"]
