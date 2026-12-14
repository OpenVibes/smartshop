"""AI that runs at home: the server's Ollama reads a comparison and says which one to buy. It only sees what's
on the cards (prices, stores, specs, notes), never the web, so it can't invent a price. Nothing leaves the
machine."""

from __future__ import annotations

from typing import Any

import httpx

from .db import Unavailable

VERDICT = """You help one person decide what to buy. Below are {n} products they are comparing, with the
offers stores gave and the specs on each card. Prices are in {currency}.

{cards}

Write a short buying verdict in plain English, no headings, at most 140 words:
1. One sentence naming the pick and why.
2. Two or three short lines "- <product>: who it's for" for the others.
3. One line on where to buy the pick (the cheapest in-stock store) and what to check before paying.
Only use facts from the cards. If a price or spec is missing, say so instead of guessing."""


def _money(v: float | None, cur: str) -> str:
    if v is None:
        return "no price"
    return f"{cur} {v:,.0f}"


def cards_text(items: list[dict[str, Any]], currency: str) -> str:
    out = []
    for i, p in enumerate(items, 1):
        lines = [f"[{i}] {p['name']}" + (f" ({p['brand']})" if p.get("brand") else "")]
        if p.get("summary"):
            lines.append(f"What: {p['summary']}")
        if p.get("why"):
            lines.append(f"Why it was picked: {p['why'][:400]}")
        offers = [f"{o['seller']} {_money(o['price'], o['currency'] or currency)}"
                  + (" (out of stock)" if o["in_stock"] is False else "") for o in p["offers"][:8]]
        lines.append("Offers: " + ("; ".join(offers) if offers else "none"))
        if p.get("rating"):
            lines.append(f"Rating: {p['rating']}/5" + (f" from {p['rating_count']} reviews" if p.get("rating_count") else ""))
        if p["specs"]:
            lines.append("Specs: " + "; ".join(f"{k}: {v}" for k, v in p["specs"][:16]))
        if p.get("pros"):
            lines.append("Pros: " + "; ".join(p["pros"][:5]))
        if p.get("cons"):
            lines.append("Cons: " + "; ".join(p["cons"][:5]))
        if p.get("notes"):
            lines.append(f"Owner's notes: {p['notes'][:300]}")
        out.append("\n".join(lines))
    return "\n\n".join(out)


class AI:
    def __init__(self, enabled: bool, ollama: str, model: str, client: httpx.AsyncClient | None = None):
        self.enabled, self.ollama, self.model = enabled, ollama, model
        self.client = client or httpx.AsyncClient(timeout=180)

    async def status(self) -> dict[str, Any]:
        if not self.enabled:
            return {"enabled": False}
        try:
            r = await self.client.get(f"{self.ollama}/api/tags", timeout=3)
            names = [m.get("name") for m in r.json().get("models", [])]
            return {"enabled": True, "model": self.model, "ready": self.model in names or
                    any(n and n.split(":")[0] == self.model.split(":")[0] for n in names)}
        except Exception:  # noqa: BLE001
            return {"enabled": True, "model": self.model, "ready": False}

    async def verdict(self, items: list[dict[str, Any]], currency: str) -> str:
        if not self.enabled:
            raise Unavailable("Local AI is turned off on this server (SMARTSHOP_AI=off).")
        prompt = VERDICT.format(n=len(items), currency=currency, cards=cards_text(items, currency))
        try:
            r = await self.client.post(f"{self.ollama}/api/generate", json={
                "model": self.model, "prompt": prompt, "stream": False, "keep_alive": "1m",
                "options": {"temperature": 0.2, "num_ctx": 8192}})
            r.raise_for_status()
            return (r.json().get("response") or "").strip()
        except httpx.HTTPError as e:
            raise Unavailable(f"The local model isn't answering ({self.model} on Ollama).") from e

    async def aclose(self) -> None:
        await self.client.aclose()
