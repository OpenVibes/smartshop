"""`changes`: what happened in the shop, read from the activity log in the words of docs/CHANGES.md.

The log keeps the shop's own words (`product.trash`, `mcp`); here they become the ones all our apps share. The
shop has no emptying of the trash, so a deleted thing's row, and with it its title, never goes away.
"""

from __future__ import annotations

from typing import Any, Iterable

from . import timewords
from .db import DB, SYSTEM_VIA, Actor, Invalid, jload

APP = "smartshop"
EVENTS = {
    "collection.create": "collection.created", "collection.update": "collection.updated",
    "collection.trash": "collection.deleted",
    "product.add": "product.created", "product.merge": "product.updated", "product.update": "product.updated",
    "product.picture": "product.updated", "product.collect": "product.updated", "product.uncollect": "product.updated",
    "product.trash": "product.deleted", "product.restore": "product.restored",
    "offer.add": "offer.created", "offer.price": "offer.price_changed", "offer.remove": "offer.deleted",
    "offer.update": "offer.updated", "ask.release": "ask.released",
    "ask.create": "ask.created", "ask.claim": "ask.claimed", "ask.done": "ask.done", "ask.failed": "ask.failed",
    "ask.cancel": "ask.cancelled", "ask.retry": "ask.retried",
    "comparison.create": "comparison.created", "comparison.update": "comparison.updated",
    "comparison.trash": "comparison.deleted",
}
REVERSED = {"created": "deleted", "deleted": "restored", "restored": "deleted"}      # what undoing it does
READERS = {"collection": "list_products", "product": "get_product", "offer": "get_product", "ask": "list_asks",
           "comparison": "list_comparisons"}
CHUNK = 300


def _money(v: Any) -> str:
    return "none" if v is None else f"{v:,.2f}".removesuffix(".00")


def _count(n: int, one: str) -> str:
    return f"{n} {one}{'' if n == 1 else 's'}"


def _summary(action: str, d: dict[str, Any]) -> str:
    """One short sentence from what the log kept."""
    offers = d.get("offers") or 0
    return {
        "product.add": f"New card with {_count(offers, 'offer')}" if offers else "New card",
        "product.merge": f"{_count(offers, 'offer')} added to the card" if offers else "Added to the card",
        "product.picture": "New picture",
        "product.collect": f"Put into {d.get('collection')}",
        "product.uncollect": f"Taken out of {d.get('collection')}",
        "offer.add": f"New offer at {_money(d.get('price'))}",
        "offer.price": f"Price {_money(d.get('from'))} → {_money(d.get('to'))}",
        "ask.create": "Waiting for an agent",
        "ask.claim": f"Taken by {d['worker']}" if d.get("worker") else "Taken by an agent",
        "ask.release": "Back in the queue, its agent went quiet",
        "ask.retry": "Asked again",
    }.get(action) or (f"Changed {', '.join(d['fields'])}" if d.get("fields") else "")


def actor(a: Actor) -> dict[str, str]:
    """The log says `web`, `api`, `mcp` or `smartshop`. A key is an agent, a signed-in person is `me`."""
    kind = a.kind or {"web": "me", SYSTEM_VIA: "app"}.get(a.via, "agent")
    if not a.kind and a.who.endswith(" (local)"):       # 0.1.0 logged the local model as if it were the person asking
        kind = "app"
    return {"type": kind, "name": a.who, "via": "system" if kind == "app" else a.via}


def describe(action: str, detail: dict[str, Any], undone: dict[str, Any] | None = None) -> dict[str, str]:
    """Kind, object and summary of one log row. For an `undo` row, `undone` is the row it took back."""
    if action == "undo":
        was = undone["action"] if undone else str(detail.get("undid") or "")
        done = describe(was, jload(undone["detail"], {}) if undone else {})
        what, _, event = done["kind"].removeprefix(APP + ".").partition(".")
        return {"kind": f"{APP}.{what}.{REVERSED.get(event, 'updated')}", "object": done["object"],
                "summary": f"Undid: {done['summary'] or event}"}
    kind = EVENTS.get(action, action)
    what = kind.partition(".")[0]
    return {"kind": f"{APP}.{kind}", "object": f"{what}:{detail[what]}" if detail.get(what) else "",
            "summary": _summary(action, detail)[:200]}


def fetch(obj: str, detail: dict[str, Any]) -> dict[str, Any] | None:
    """The shop's own MCP tool that shows more about an object."""
    what, _, i = obj.partition(":")
    args = {"collection": {"collection": i}, "ask": {"status": ""}, "comparison": {}}.get(what)
    if args is None:
        if not detail.get("product"):
            return None
        args = {"product": detail["product"]}
    return {"tool": READERS[what], "arguments": args}


def wanted(kinds: str | Iterable[str] | None) -> list[str]:
    names = kinds.split(",") if isinstance(kinds, str) else kinds or []
    clean = [k.strip().lower().removeprefix(APP + ".") for k in names if k and k.strip()]
    return [f"{APP}.{k}" for k in clean if k != APP]


class Changes:
    def __init__(self, db: DB, tz: str = "UTC") -> None:
        self.db, self.tz = db, timewords.zone(tz)

    def list(self, start: str | None = None, end: str | None = None, kinds: str | Iterable[str] | None = None,
             who: str | None = None, limit: int = 50, cursor: str | None = None) -> dict[str, Any]:
        where, args = timewords.within(start, end, tz=self.tz, created="t")
        if cursor and not str(cursor).isdigit():
            raise Invalid("That cursor isn't one of ours. Start from the first page.")
        below = int(cursor) if cursor else None
        limit, names, who = max(1, min(200, limit)), wanted(kinds), (who or "").strip().lower()
        found: list[dict[str, Any]] = []
        while len(found) <= limit:
            now = where + (["id<?"] if below is not None else [])
            rows = self.db.q(f"SELECT * FROM activity {'WHERE ' + ' AND '.join(now) if now else ''} ORDER BY id DESC LIMIT ?",
                             (*args, *([below] if below is not None else []), CHUNK))
            for c in self._out(rows):
                if names and not any(c["kind"] == k or c["kind"].startswith(k + ".") for k in names):
                    continue
                if who and who not in (c["actor"]["type"], c["actor"]["name"].lower()):
                    continue
                found.append(c)
            if len(rows) < CHUNK:
                break
            below = rows[-1]["id"]
        page = found[:limit]
        return {"changes": page, "next_cursor": str(page[-1]["id"]) if len(found) > limit else None}

    def _out(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        details = {r["id"]: jload(r["detail"], {}) for r in rows}
        ids = [d["activity"] for r in rows if r["action"] == "undo" and (d := details[r["id"]]).get("activity")]
        undone = {r["id"]: r for r in self.db.q(
            f"SELECT id, action, detail FROM activity WHERE id IN ({','.join('?' * len(ids)) or 'NULL'})", ids)}
        out = []
        for r in rows:
            said = describe(r["action"], details[r["id"]], undone.get(details[r["id"]].get("activity")))
            out.append({"id": r["id"], "at": timewords.iso(r["t"], self.tz), "kind": said["kind"], "object": said["object"],
                        "title": r["target"], "actor": actor(Actor(r["who"], r["via"], r["actor_type"])),
                        "summary": said["summary"], "can_undo": bool(r["undo"]) and not r["undone_at"],
                        "undone": bool(r["undone_at"])})
        return out
