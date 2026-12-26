"""REST API under /api/v1 for the web app, phone apps, scripts and the agent runner."""

from __future__ import annotations

import asyncio
import json
import time
from typing import Annotated, Any

from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from .db import Invalid
from .deps import current, need_full
from .shop import Shop

router = APIRouter(prefix="/api/v1")

From = Annotated[str | None, Query(alias="from")]        # `from`, `to` and `by`: docs/CHANGES.md


def shop(request: Request) -> Shop:
    return request.app.state.shop


# ---------------------------------------------------------------------------- bodies

class CollectionIn(BaseModel):
    name: str
    description: str = ""
    emoji: str = ""
    budget: float | None = None


class CollectionPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    emoji: str | None = None
    budget: float | None = None
    clear_budget: bool = False


class OfferIn(BaseModel):
    url: str
    seller: str = ""
    price: float | None = None
    mrp: float | None = None
    currency: str = ""
    in_stock: bool | None = None
    delivery: str = ""
    note: str = ""


class ProductIn(BaseModel):
    name: str = ""
    collections: list[str | int] = Field(default_factory=list)
    brand: str = ""
    category: str = ""
    summary: str = ""
    why: str = ""
    notes: str = ""
    specs: list[list[str]] | dict[str, str] | None = None
    pros: list[str] | None = None
    cons: list[str] | None = None
    rating: float | None = None
    rating_count: int | None = None
    image_url: str = ""
    image_base64: str = ""
    offers: list[OfferIn] = Field(default_factory=list)
    target_price: float | None = None
    status: str = "idea"
    read_links: bool = False
    ask_id: int | None = None


class ProductPatch(BaseModel):
    name: str | None = None
    brand: str | None = None
    category: str | None = None
    summary: str | None = None
    why: str | None = None
    notes: str | None = None
    specs: list[list[str]] | dict[str, str] | None = None
    pros: list[str] | None = None
    cons: list[str] | None = None
    rating: float | None = None
    target_price: float | str | None = None
    status: str | None = None
    favorite: bool | None = None


class LinkIn(BaseModel):
    collection: str | int
    on: bool = True


class PictureIn(BaseModel):
    image_url: str = ""
    image_base64: str = ""


class AddOfferIn(OfferIn):
    read_link: bool = True


class OfferPatch(BaseModel):
    seller: str | None = None
    price: float | None = None
    mrp: float | None = None
    in_stock: bool | None = None
    delivery: str | None = None
    note: str | None = None


class UrlIn(BaseModel):
    url: str


class AskIn(BaseModel):
    prompt: str
    collection: str | int | None = None
    budget: float | None = None
    agent: str = ""


class ClaimIn(BaseModel):
    worker: str
    agent: str = ""
    agents: list[str] = Field(default_factory=list)


class NoteIn(BaseModel):
    text: str


class FinishIn(BaseModel):
    summary: str = ""
    failed: bool = False


class CompareIn(BaseModel):
    products: list[int]
    name: str = ""
    collection: str | int | None = None
    verdict: str = ""


class ComparisonPatch(BaseModel):
    name: str | None = None
    products: list[int] | None = None
    verdict: str | None = None


# ---------------------------------------------------------------------------- overview, collections

@router.get("/overview")
def overview(request: Request) -> dict[str, Any]:
    current(request)
    out = shop(request).overview()
    out["runners"] = runners(request)["runners"]
    return out


@router.get("/collections")
def collections(request: Request, start: From = None, to: str | None = None, by: str = "") -> dict[str, Any]:
    current(request)
    return {"collections": shop(request).collections(start, to, by)}


@router.post("/collections")
def create_collection(body: CollectionIn, request: Request) -> dict[str, Any]:
    c = need_full(request)
    col, created = shop(request).create_collection(c.actor, body.name, body.description, body.emoji, body.budget)
    return {"collection": col, "created": created}


@router.get("/collections/{ref}")
def get_collection(ref: str, request: Request, q: str = "", sort: str = "new", status: str = "",
                   category: str = "", start: From = None, to: str | None = None, by: str = "") -> dict[str, Any]:
    current(request)
    s = shop(request)
    col = s.collection_out(s.collection_row(ref))
    return {"collection": col, "products": s.products(col["id"], q, status, category, sort=sort, start=start, end=to, by=by),
            "asks": [a for a in s.asks("", 30) if a["collection"] and a["collection"]["id"] == col["id"]][:8]}


@router.patch("/collections/{ref}")
def patch_collection(ref: str, body: CollectionPatch, request: Request) -> dict[str, Any]:
    c = need_full(request)
    budget: Any = "keep"
    if body.clear_budget:
        budget = None
    elif body.budget is not None:
        budget = body.budget
    return {"collection": shop(request).update_collection(c.actor, ref, body.name, body.description, body.emoji, budget)}


@router.delete("/collections/{ref}")
def delete_collection(ref: str, request: Request) -> dict[str, Any]:
    return shop(request).trash_collection(need_full(request).actor, ref)


@router.get("/categories")
def categories(request: Request) -> dict[str, Any]:
    current(request)
    return {"categories": shop(request).categories()}


# ---------------------------------------------------------------------------- products

@router.get("/products")
def products(request: Request, q: str = "", collection: str = "", status: str = "", category: str = "",
             favorite: bool = False, sort: str = "new", trashed: bool = False, limit: int = 500,
             start: From = None, to: str | None = None, by: str = "") -> dict[str, Any]:
    current(request)
    return {"products": shop(request).products(collection or None, q, status, category, favorite, sort, limit, trashed,
                                               start, to, by)}


@router.post("/products")
def add_product(body: ProductIn, request: Request) -> dict[str, Any]:
    c = need_full(request)
    d = body.model_dump()
    offers = [o for o in d.pop("offers")]
    name, cols = d.pop("name"), d.pop("collections")
    return shop(request).add_product(c.actor, name, cols, offers=offers, **d)


@router.get("/products/{pid}")
def get_product(pid: int, request: Request) -> dict[str, Any]:
    current(request)
    s = shop(request)
    p = s.product(pid)
    p["comparisons"] = [x for x in s.comparisons() if pid in x["products"]]
    return {"product": p}


@router.patch("/products/{pid}")
def patch_product(pid: int, body: ProductPatch, request: Request) -> dict[str, Any]:
    c = need_full(request)
    fields = body.model_dump(exclude_unset=True)
    return {"product": shop(request).update_product(c.actor, pid, **fields)}


@router.delete("/products/{pid}")
def delete_product(pid: int, request: Request) -> dict[str, Any]:
    return shop(request).trash_product(need_full(request).actor, pid)


@router.post("/products/{pid}/restore")
def restore_product(pid: int, request: Request) -> dict[str, Any]:
    return {"product": shop(request).restore_product(need_full(request).actor, pid)}


@router.post("/products/{pid}/collections")
def link(pid: int, body: LinkIn, request: Request) -> dict[str, Any]:
    return {"product": shop(request).link(need_full(request).actor, pid, body.collection, body.on)}


@router.post("/products/{pid}/picture")
def picture(pid: int, body: PictureIn, request: Request) -> dict[str, Any]:
    return {"product": shop(request).set_picture(need_full(request).actor, pid, body.image_url, body.image_base64)}


@router.post("/products/{pid}/offers")
def add_offer(pid: int, body: AddOfferIn, request: Request) -> dict[str, Any]:
    c = need_full(request)
    d = body.model_dump()
    return shop(request).add_offer(c.actor, pid, d.pop("url"), read_link=d.pop("read_link"), **d)


@router.post("/products/{pid}/check")
def check_product(pid: int, request: Request) -> dict[str, Any]:
    c = need_full(request)
    s = shop(request)
    results = [s.check_offer(c.actor, o["id"]) for o in s.product(pid)["offers"]]
    return {"checked": len(results), "ok": sum(1 for r in results if r["ok"]),
            "errors": [r["error"] for r in results if not r["ok"]], "product": s.product(pid)}


@router.patch("/offers/{oid}")
def patch_offer(oid: int, body: OfferPatch, request: Request) -> dict[str, Any]:
    c = need_full(request)
    return {"product": shop(request).update_offer(c.actor, oid, **body.model_dump(exclude_unset=True))}


@router.delete("/offers/{oid}")
def delete_offer(oid: int, request: Request) -> dict[str, Any]:
    return {"product": shop(request).remove_offer(need_full(request).actor, oid)}


@router.post("/offers/{oid}/check")
def check_offer(oid: int, request: Request) -> dict[str, Any]:
    return shop(request).check_offer(need_full(request).actor, oid)


@router.post("/links/preview")
def preview(body: UrlIn, request: Request) -> dict[str, Any]:
    need_full(request)
    return {"link": shop(request).preview_link(body.url)}


@router.get("/images/{name}")
def image(name: str, request: Request) -> FileResponse:
    current(request)
    return FileResponse(shop(request).image_path(name), media_type="image/webp",
                        headers={"Cache-Control": "private, max-age=31536000, immutable"})


# ---------------------------------------------------------------------------- asks

@router.get("/asks")
def asks(request: Request, status: str = "", limit: int = 50, start: From = None, to: str | None = None,
         by: str = "") -> dict[str, Any]:
    current(request)
    return {"asks": shop(request).asks(status, max(1, min(200, limit)), start, to, by), "runners": runners(request)["runners"]}


@router.post("/asks")
def create_ask(body: AskIn, request: Request) -> dict[str, Any]:
    c = need_full(request)
    return {"ask": shop(request).create_ask(c.actor, body.prompt, body.collection, body.budget, body.agent)}


@router.get("/asks/{aid}")
def get_ask(aid: int, request: Request) -> dict[str, Any]:
    current(request)
    s = shop(request)
    return {"ask": s.ask_out(s.ask_row(aid), products=True)}


@router.post("/asks/{aid}/cancel")
def cancel_ask(aid: int, request: Request) -> dict[str, Any]:
    return {"ask": shop(request).cancel_ask(need_full(request).actor, aid)}


@router.post("/asks/{aid}/retry")
def retry_ask(aid: int, request: Request) -> dict[str, Any]:
    return {"ask": shop(request).retry_ask(need_full(request).actor, aid)}


@router.post("/asks/claim")
def claim(body: ClaimIn, request: Request) -> dict[str, Any]:
    """For runners: report in, and take the oldest waiting ask for one of `agents` (or `agent`)."""
    c = need_full(request)
    s = shop(request)
    agents = [a.strip().lower() for a in (body.agents or [body.agent]) if a is not None][:8] or [""]
    seen = s.db.meta("runners", {})
    seen[body.worker[:80]] = {"at": time.time(), "agents": [a for a in agents if a], "key": c.token["name"]}
    s.db.set_meta("runners", {k: v for k, v in seen.items() if time.time() - v["at"] < 7 * 86400})
    for a in agents:
        got = s.claim_ask(c.actor, f"{body.worker[:60]}" + (f" · {a}" if a else ""), a)
        if got:
            got["currency"] = s.currency
            return {"ask": got, "agent": a}
    return {"ask": None}


@router.post("/asks/{aid}/lease")
def lease(aid: int, request: Request) -> dict[str, Any]:
    """For runners: keep the claim alive while the agent works. Returns the ask's status (stop if not working)."""
    need_full(request)
    s = shop(request)
    s._renew(aid)
    return {"status": s.ask_row(aid)["status"]}


@router.post("/asks/{aid}/notes")
def note(aid: int, body: NoteIn, request: Request) -> dict[str, Any]:
    return shop(request).ask_note(need_full(request).actor, aid, body.text)


@router.post("/asks/{aid}/finish")
def finish(aid: int, body: FinishIn, request: Request) -> dict[str, Any]:
    return {"ask": shop(request).finish_ask(need_full(request).actor, aid, body.summary, body.failed)}


@router.get("/runners")
def runners(request: Request) -> dict[str, Any]:
    current(request)
    now = time.time()
    seen = shop(request).db.meta("runners", {})
    return {"runners": sorted(({"name": k, "agents": v.get("agents", []), "last_seen_s": int(now - v["at"]),
                                "online": now - v["at"] < 90} for k, v in seen.items()),
                              key=lambda r: r["last_seen_s"])}


# ---------------------------------------------------------------------------- comparisons

@router.get("/comparisons")
def comparisons(request: Request, start: From = None, to: str | None = None, by: str = "") -> dict[str, Any]:
    current(request)
    return {"comparisons": shop(request).comparisons(start, to, by)}


@router.post("/comparisons")
def create_comparison(body: CompareIn, request: Request) -> dict[str, Any]:
    c = need_full(request)
    return {"comparison": shop(request).create_comparison(c.actor, body.name, body.products, body.collection,
                                                          body.verdict)}


@router.post("/compare")
def compare(body: CompareIn, request: Request) -> dict[str, Any]:
    current(request)
    return {"view": shop(request).compare(body.products)}


@router.get("/comparisons/{cid}")
def get_comparison(cid: int, request: Request) -> dict[str, Any]:
    current(request)
    s = shop(request)
    return {"comparison": s.comparison_out(s.comparison_row(cid), view=True)}


@router.patch("/comparisons/{cid}")
def patch_comparison(cid: int, body: ComparisonPatch, request: Request) -> dict[str, Any]:
    c = need_full(request)
    return {"comparison": shop(request).update_comparison(c.actor, cid, body.name, body.products, body.verdict)}


@router.delete("/comparisons/{cid}")
def delete_comparison(cid: int, request: Request) -> dict[str, Any]:
    return shop(request).trash_comparison(need_full(request).actor, cid)


@router.post("/comparisons/{cid}/verdict")
async def ai_verdict(cid: int, request: Request) -> dict[str, Any]:
    """The server's own model writes the verdict from the cards, and it's saved on the comparison."""
    c = need_full(request)
    s = shop(request)
    view = s.compare(s.comparison_out(s.comparison_row(cid))["products"])
    if len(view["items"]) < 2:
        raise Invalid("This comparison has fewer than two products left.")
    text = await request.app.state.ai.verdict(view["items"], s.currency)
    from .db import Actor  # noqa: PLC0415
    who = Actor(f"{request.app.state.ai.model} (local)", c.actor.via)
    return {"comparison": await asyncio.to_thread(s.update_comparison, who, cid, None, None, text)}


@router.get("/ai")
async def ai_status(request: Request) -> dict[str, Any]:
    current(request)
    return await request.app.state.ai.status()


# ---------------------------------------------------------------------------- activity, live events

@router.get("/changes")
def changes(request: Request, start: From = None, to: str | None = None, kinds: str | None = None,
            actor: str | None = None, limit: int = 50, cursor: str | None = None) -> dict[str, Any]:
    """What was made, changed or deleted, by whom, newest first. `kinds` are separated by commas."""
    current(request)
    return shop(request).changes.list(start, to, kinds, actor, limit, cursor)


@router.get("/activity")
def activity(request: Request, limit: int = 60, before: int | None = None, start: From = None,
             to: str | None = None) -> dict[str, Any]:
    """The same log in the shop's own words, with what undo needs."""
    current(request)
    return {"activity": shop(request).activity(limit, before, start, to)}


@router.post("/activity/{aid}/undo")
def undo(aid: int, request: Request) -> dict[str, Any]:
    return shop(request).undo(need_full(request).actor, aid)


@router.get("/stream")
async def stream(request: Request) -> StreamingResponse:
    current(request)
    bus = request.app.state.bus
    q = bus.subscribe()

    async def gen():  # type: ignore[no-untyped-def]
        try:
            yield "retry: 3000\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    e = await asyncio.wait_for(q.get(), 20)
                    yield f"data: {json.dumps(e)}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        finally:
            bus.unsubscribe(q)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
