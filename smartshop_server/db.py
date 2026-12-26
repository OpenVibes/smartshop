"""SQLite storage: one file in the data volume, WAL mode, a connection per thread, a schema version row.

Product pictures are files beside it (`images/<sha>.webp`), downloaded once so a card never breaks when a
store moves or blocks its image.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator

from .notify import init_outbox

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS schema_version(version INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL DEFAULT '',
  password TEXT,
  role TEXT NOT NULL DEFAULT 'member',            -- owner | member
  created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS tokens(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind TEXT NOT NULL,                             -- session | key
  name TEXT NOT NULL DEFAULT '',
  prefix TEXT NOT NULL,
  hash TEXT UNIQUE NOT NULL,
  scope TEXT NOT NULL DEFAULT 'full',             -- full | read
  created_at REAL NOT NULL, last_used_at REAL, expires_at REAL
);

CREATE TABLE IF NOT EXISTS collections(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  slug TEXT UNIQUE NOT NULL,
  name TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  emoji TEXT NOT NULL DEFAULT '',
  budget REAL,                                    -- for the whole collection, optional
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  trashed_at REAL
);

CREATE TABLE IF NOT EXISTS products(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  norm TEXT NOT NULL,                             -- lower-cased name for merging duplicates
  brand TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '',               -- one line: what it is
  why TEXT NOT NULL DEFAULT '',                   -- why it fits (usually from the agent)
  notes TEXT NOT NULL DEFAULT '',                 -- the user's own notes
  specs TEXT NOT NULL DEFAULT '[]',               -- [[key, value], …]
  pros TEXT NOT NULL DEFAULT '[]',
  cons TEXT NOT NULL DEFAULT '[]',
  rating REAL, rating_count INTEGER,
  image TEXT,                                     -- sha of images/<sha>.webp
  image_source TEXT NOT NULL DEFAULT '',
  target_price REAL,
  status TEXT NOT NULL DEFAULT 'idea',            -- idea | shortlist | bought | skip
  favorite INTEGER NOT NULL DEFAULT 0,
  ask_id INTEGER,
  added_by TEXT NOT NULL DEFAULT '',
  added_via TEXT NOT NULL DEFAULT '',
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  trashed_at REAL
);
CREATE INDEX IF NOT EXISTS products_norm ON products(norm);

CREATE TABLE IF NOT EXISTS product_collections(
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  collection_id INTEGER NOT NULL REFERENCES collections(id) ON DELETE CASCADE,
  added_at REAL NOT NULL,
  PRIMARY KEY(product_id, collection_id)
);

CREATE TABLE IF NOT EXISTS offers(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
  seller TEXT NOT NULL,
  domain TEXT NOT NULL DEFAULT '',
  url TEXT NOT NULL,
  price REAL,                                     -- null = price unknown
  mrp REAL,                                       -- list price, when the store shows one
  currency TEXT NOT NULL DEFAULT 'INR',
  in_stock INTEGER,                               -- 1, 0 or null (unknown)
  delivery TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT '',
  checked_at REAL,                                -- when a price was last seen
  checked_by TEXT NOT NULL DEFAULT '',
  check_error TEXT NOT NULL DEFAULT '',           -- why SmartShop's own check failed last time
  auto_checked_at REAL,                           -- SmartShop's own last try, success or not
  created_at REAL NOT NULL,
  trashed_at REAL
);
CREATE INDEX IF NOT EXISTS offers_product ON offers(product_id);

CREATE TABLE IF NOT EXISTS prices(
  offer_id INTEGER NOT NULL REFERENCES offers(id) ON DELETE CASCADE,
  price REAL NOT NULL,
  at REAL NOT NULL,
  by TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS prices_offer ON prices(offer_id, at);

CREATE TABLE IF NOT EXISTS comparisons(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  collection_id INTEGER,
  products TEXT NOT NULL DEFAULT '[]',            -- product ids in column order
  verdict TEXT NOT NULL DEFAULT '',
  verdict_by TEXT NOT NULL DEFAULT '',
  verdict_at REAL,
  created_by TEXT NOT NULL DEFAULT '',
  created_at REAL NOT NULL,
  updated_at REAL NOT NULL,
  trashed_at REAL
);

CREATE TABLE IF NOT EXISTS asks(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  prompt TEXT NOT NULL,
  collection_id INTEGER,
  budget REAL,                                    -- per item, optional
  agent TEXT NOT NULL DEFAULT '',                 -- wanted agent: '' (any), claude, codex…
  status TEXT NOT NULL DEFAULT 'queued',          -- queued | working | done | failed | cancelled
  worker TEXT NOT NULL DEFAULT '',                -- who picked it up
  lease_until REAL,
  notes TEXT NOT NULL DEFAULT '[]',               -- [{at, text}] progress lines from the agent
  summary TEXT NOT NULL DEFAULT '',
  created_by TEXT NOT NULL DEFAULT '',
  created_at REAL NOT NULL,
  started_at REAL,
  finished_at REAL
);
CREATE INDEX IF NOT EXISTS asks_status ON asks(status, created_at);

CREATE TABLE IF NOT EXISTS activity(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  t REAL NOT NULL,
  who TEXT NOT NULL,
  via TEXT NOT NULL,                              -- web | api | mcp | smartshop | cli
  action TEXT NOT NULL,
  target TEXT NOT NULL DEFAULT '',
  detail TEXT NOT NULL DEFAULT '{}',
  undo TEXT,                                      -- JSON recipe, null when it can't be undone
  undone_at REAL
);
"""

# Columns that came after 0.1.0: (table, column, type). They may be null, so an older version can still open the file.
ADDED = [("asks", "updated_at", "REAL"), ("activity", "actor_type", "TEXT"),
         ("activity", "quiet", "INTEGER")]          # 1: only `changes` shows the line, GET /activity stays as it was


class ShopError(Exception):
    status = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class Invalid(ShopError):
    status = 400


class Unauthorized(ShopError):
    status = 401


class Forbidden(ShopError):
    status = 403


class NotFound(ShopError):
    status = 404


class Conflict(ShopError):
    status = 409


class TooLarge(ShopError):
    status = 413


class TooMany(ShopError):
    status = 429


class Unavailable(ShopError):
    status = 503


@dataclass(frozen=True)
class Actor:
    """Who made a change: a person's name or an API key's name, and how (web, api, mcp, smartshop)."""

    who: str
    via: str
    kind: str | None = None                         # me | agent | app, where `via` doesn't tell


SYSTEM_VIA = "smartshop"
SYSTEM = Actor("SmartShop", SYSTEM_VIA)


def iso(ts: float | None) -> str | None:
    if ts is None:
        return None
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def jload(v: Any, default: Any = None) -> Any:
    if v is None or v == "":
        return default
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return default


def jdump(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


class DB:
    def __init__(self, path: Path | str):
        self.path = str(path)
        self._local = threading.local()
        c = sqlite3.connect(self.path, timeout=30)
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        init_outbox(c)
        for table, column, kind in ADDED:
            if column not in {r[1] for r in c.execute(f"PRAGMA table_info({table})")}:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
        if c.execute("SELECT version FROM schema_version").fetchone() is None:
            c.execute("INSERT INTO schema_version(version) VALUES(?)", (SCHEMA_VERSION,))
        c.commit()
        c.close()

    def conn(self) -> sqlite3.Connection:
        c = getattr(self._local, "c", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=30, isolation_level=None, check_same_thread=False)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA synchronous=NORMAL")
            c.execute("PRAGMA busy_timeout=30000")
            self._local.c, self._local.after = c, []
        return c

    def after(self, fn: Callable[[], Any]) -> None:
        """Run `fn` once the open transaction is saved (never, if it fails); at once when there is none."""
        if self.conn().in_transaction:
            self._local.after.append(fn)
        else:
            fn()

    def q(self, sql: str, args: tuple | list | dict = ()) -> list[dict[str, Any]]:
        return [dict(r) for r in self.conn().execute(sql, args).fetchall()]

    def one(self, sql: str, args: tuple | list | dict = ()) -> dict[str, Any] | None:
        r = self.conn().execute(sql, args).fetchone()
        return dict(r) if r else None

    def val(self, sql: str, args: tuple | list | dict = (), default: Any = None) -> Any:
        r = self.conn().execute(sql, args).fetchone()
        return r[0] if r and r[0] is not None else default

    def x(self, sql: str, args: tuple | list | dict = ()) -> sqlite3.Cursor:
        return self.conn().execute(sql, args)

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        c = self.conn()
        if c.in_transaction:
            yield c
            return
        c.execute("BEGIN IMMEDIATE")
        try:
            yield c
            c.execute("COMMIT")
        except BaseException:
            self._local.after = []
            c.execute("ROLLBACK")
            raise
        done, self._local.after = self._local.after, []
        for fn in done:
            fn()

    def meta(self, key: str, default: Any = None) -> Any:
        return jload(self.val("SELECT value FROM meta WHERE key=?", (key,)), default)

    def set_meta(self, key: str, value: Any) -> None:
        self.x("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
               (key, jdump(value)))
