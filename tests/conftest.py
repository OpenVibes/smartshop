from __future__ import annotations

import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from smartshop_server.app import create_app
from smartshop_server.config import Settings

EMAIL, PASSWORD = "owner@example.com", "correct-horse-battery"


def settings(tmp: Path, **kw) -> Settings:
    kw.setdefault("run_background", False)
    return Settings(data=tmp / "data", ai=False, allow_private_fetch=True, refresh_hours=0, **kw)


@pytest.fixture()
def app(tmp_path):
    return create_app(settings(tmp_path))


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        r = c.post("/api/v1/auth/register", json={"email": EMAIL, "password": PASSWORD})
        assert r.status_code == 200, r.text
        c.headers["X-SmartShop"] = "1"
        yield c


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


PNG = None


def png() -> bytes:
    global PNG
    if PNG is None:
        import io

        from PIL import Image

        buf = io.BytesIO()
        Image.new("RGB", (40, 30), "#3366cc").save(buf, "PNG")
        PNG = buf.getvalue()
    return PNG


class Store:
    """A tiny fake store: product pages with JSON-LD, Open Graph or nothing, plus a picture."""

    pages: dict[str, tuple[int, str, bytes]] = {}

    def __init__(self) -> None:
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}"
        store = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):  # noqa: D401
                pass

            def do_GET(self):  # noqa: N802
                status, ctype, body = store.pages.get(self.path, (404, "text/plain", b"nope"))
                if status in (301, 302):
                    self.send_response(status)
                    self.send_header("Location", body.decode())
                    self.end_headers()
                    return
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self.pages = {"/pic.png": (200, "image/png", png())}
        self.srv = ThreadingHTTPServer(("127.0.0.1", self.port), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def page(self, path: str, html: str, status: int = 200) -> str:
        self.pages[path] = (status, "text/html; charset=utf-8", html.encode())
        return self.url + path

    def stop(self) -> None:
        self.srv.shutdown()


@pytest.fixture()
def store():
    s = Store()
    yield s
    s.stop()


class LiveServer:
    def __init__(self, tmp: Path, **kw):
        import uvicorn

        self.port = free_port()
        self.app = create_app(settings(tmp, port=self.port, **kw))
        self.server = uvicorn.Server(uvicorn.Config(self.app, host="127.0.0.1", port=self.port, log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)
        self.thread.start()
        for _ in range(100):
            if self.server.started:
                break
            time.sleep(0.05)
        self.url = f"http://127.0.0.1:{self.port}"
        user = self.app.state.auth.register(EMAIL, PASSWORD)
        self.key, _ = self.app.state.auth.issue(user["id"], "key", "test-agent", "full")

    def stop(self) -> None:
        self.server.should_exit = True
        self.thread.join(10)


@pytest.fixture()
def live(tmp_path):
    s = LiveServer(tmp_path)
    yield s
    s.stop()
