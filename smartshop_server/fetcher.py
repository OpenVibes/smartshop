"""The link reader: fetch a store page and read the product out of it.

Stores describe products for search engines: JSON-LD `Product` blocks, Open Graph and `product:price` meta
tags, microdata `itemprop="price"`. SmartShop reads those, so most store links give a name, a picture, a
price and the stock state without any per-store code. Some big stores refuse automated requests; then the
link is kept and the agent (or you) supplies the price.

Only public addresses are fetched: every hop of a redirect is resolved and refused if it points at a
private, loopback, link-local or tailnet address, so a link can't be used to reach the server's own apps.
"""

from __future__ import annotations

import io
import ipaddress
import json
import re
import socket
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit, parse_qsl, urlencode

import httpx

from .db import Invalid

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0 Safari/537.36")
PAGE_MAX = 4 << 20
IMAGE_MAX = 10 << 20
TRACKING = re.compile(r"^(utm_|ref$|ref_|tag$|affid|affExtParam|_encoding|psc$|pd_rd|pf_rd|content-id|qid$|sr$|"
                      r"keywords$|crid$|sprefix$|th$|linkCode$|ascsubtag|fbclid|gclid|srsltid)", re.I)

SELLERS = {
    "amazon.in": "Amazon", "amazon.com": "Amazon", "amzn.in": "Amazon", "amzn.to": "Amazon",
    "flipkart.com": "Flipkart", "croma.com": "Croma", "reliancedigital.in": "Reliance Digital",
    "vijaysales.com": "Vijay Sales", "tatacliq.com": "Tata CLiQ", "jiomart.com": "JioMart",
    "mdcomputers.in": "MD Computers", "primeabgb.com": "PrimeABGB", "vedantcomputers.com": "Vedant Computers",
    "theitdepot.com": "The IT Depot", "elitehubs.com": "Elitehubs", "robu.in": "Robu", "meesho.com": "Meesho",
    "myntra.com": "Myntra", "ajio.com": "AJIO", "nykaa.com": "Nykaa", "snapdeal.com": "Snapdeal",
    "bestbuy.com": "Best Buy", "walmart.com": "Walmart", "newegg.com": "Newegg", "ebay.com": "eBay",
    "aliexpress.com": "AliExpress", "apple.com": "Apple Store", "samsung.com": "Samsung", "dell.com": "Dell",
    "lenovo.com": "Lenovo", "hp.com": "HP", "decathlon.in": "Decathlon", "ikea.com": "IKEA",
    "pepperfry.com": "Pepperfry", "bigbasket.com": "bigbasket", "blinkit.com": "Blinkit", "zeptonow.com": "Zepto",
    "swiggy.com": "Swiggy Instamart", "shopclues.com": "ShopClues", "boat-lifestyle.com": "boAt",
    "oneplus.in": "OnePlus", "mi.com": "Xiaomi", "logitech.com": "Logitech", "anker.com": "Anker",
}


# ---------------------------------------------------------------------------- urls and sellers

def clean_url(url: str) -> str:
    """Normalise a product link: https/http only, no fragment, no tracking parameters."""
    url = (url or "").strip()
    if not re.match(r"^https?://", url, re.I):
        raise Invalid("Links must start with https:// or http://.")
    if len(url) > 2000:
        raise Invalid("That link is too long.")
    s = urlsplit(url)
    if not s.hostname:
        raise Invalid("That link has no host.")
    query = urlencode([(k, v) for k, v in parse_qsl(s.query, keep_blank_values=True) if not TRACKING.match(k)])
    path = re.sub(r"/ref=[^/]*$", "", s.path)  # Amazon's /ref=… tail
    return urlunsplit((s.scheme.lower(), s.netloc.lower(), path or "/", query, ""))


def domain_of(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def seller_for(url: str) -> str:
    d = domain_of(url)
    parts = d.split(".")
    for i in range(len(parts) - 1):
        key = ".".join(parts[i:])
        if key in SELLERS:
            return SELLERS[key]
    core = parts[-3] if len(parts) >= 3 and parts[-2] in ("co", "com") else (parts[-2] if len(parts) >= 2 else d)
    return core.replace("-", " ").title() or "Store"


# ---------------------------------------------------------------------------- safe fetch

def _check_host(host: str, allow_private: bool) -> None:
    if allow_private:
        return
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as e:
        raise Invalid(f"Couldn't find the store's address ({host}).") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%")[0])
        if not ip.is_global or ip.is_multicast:
            raise Invalid("That link points at a private address; SmartShop only reads public stores.")


def fetch(url: str, *, accept: str, limit: int, allow_private: bool = False, timeout: float = 15.0,
          client: httpx.Client | None = None) -> tuple[str, str, bytes]:
    """GET a public URL, following up to 5 redirects by hand (each hop checked). Returns (final url,
    content type, body)."""
    own = client is None
    client = client or httpx.Client(timeout=timeout, follow_redirects=False,
                                    headers={"User-Agent": UA, "Accept-Language": "en-IN,en;q=0.9"})
    try:
        for _ in range(6):
            s = urlsplit(url)
            if s.scheme not in ("http", "https") or not s.hostname:
                raise Invalid("Only http and https links can be read.")
            _check_host(s.hostname, allow_private)
            with client.stream("GET", url, headers={"Accept": accept}) as r:
                if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                    url = urljoin(url, r.headers["location"])
                    continue
                if r.status_code >= 400:
                    raise Invalid(f"The store answered HTTP {r.status_code}"
                                  + (" (it refuses automated requests)" if r.status_code in (403, 429, 503, 529) else "")
                                  + ".")
                body = bytearray()
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > limit:
                        raise Invalid("That page is too large to read.")
                return str(r.url), r.headers.get("content-type", ""), bytes(body)
        raise Invalid("Too many redirects.")
    except httpx.HTTPError as e:
        raise Invalid(f"Couldn't reach the store ({type(e).__name__}).") from e
    finally:
        if own:
            client.close()


# ---------------------------------------------------------------------------- page parsing

class _Collector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.ld: list[str] = []
        self.meta: dict[str, str] = {}
        self.itemprop: dict[str, str] = {}
        self.title = ""
        self.canonical = ""
        self._in_ld = False
        self._in_title = False
        self._buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "script" and "ld+json" in a.get("type", "").lower():
            self._in_ld, self._buf = True, []
        elif tag == "meta":
            key = (a.get("property") or a.get("name") or a.get("itemprop") or "").lower()
            if key and a.get("content") and key not in self.meta:
                self.meta[key] = a["content"].strip()
        elif tag == "title":
            self._in_title = True
        elif tag == "link" and "canonical" in a.get("rel", "").lower() and a.get("href"):
            self.canonical = a["href"]
        if a.get("itemprop") and a.get("content") and tag != "meta":
            self.itemprop.setdefault(a["itemprop"].lower(), a["content"].strip())

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._in_ld:
            self._in_ld = False
            self.ld.append("".join(self._buf))
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_ld:
            self._buf.append(data)
        elif self._in_title and len(self.title) < 400:
            self.title += data


def parse_price(v: Any) -> float | None:
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if v > 0 else None
    s = re.sub(r"[^\d.,]", "", str(v))
    if not s:
        return None
    if "," in s and "." in s and s.rfind(",") > s.rfind("."):   # 1.299,00
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        f = float(s)
    except ValueError:
        return None
    return f if f > 0 else None


def _walk(node: Any) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    if isinstance(node, list):
        for x in node:
            out += _walk(x)
    elif isinstance(node, dict):
        out.append(node)
        for k in ("@graph", "mainEntity", "itemListElement", "item", "hasVariant"):
            if k in node:
                out += _walk(node[k])
    return out


def _types(d: dict[str, Any]) -> set[str]:
    t = d.get("@type")
    return {str(x).split("/")[-1] for x in (t if isinstance(t, list) else [t]) if x}


def _first(v: Any) -> Any:
    return v[0] if isinstance(v, list) and v else v


def _text(v: Any) -> str:
    v = _first(v)
    if isinstance(v, dict):
        v = v.get("name") or v.get("@value") or ""
    return re.sub(r"\s+", " ", str(v or "")).strip()


def _image(v: Any) -> str:
    v = _first(v)
    if isinstance(v, dict):
        v = v.get("url") or v.get("contentUrl") or ""
    return str(v or "").strip()


def _offer(o: Any) -> dict[str, Any]:
    o = _first(o)
    if not isinstance(o, dict):
        return {}
    if "AggregateOffer" in _types(o) and not o.get("price"):
        price = parse_price(o.get("lowPrice"))
    else:
        price = parse_price(o.get("price"))
        if price is None and isinstance(o.get("priceSpecification"), (dict, list)):
            price = parse_price(_first(o["priceSpecification"]).get("price"))
        if price is None and o.get("offers"):
            return _offer(o["offers"])
    avail = str(o.get("availability") or "").lower()
    stock = None
    if avail:
        stock = 0 if any(w in avail for w in ("outofstock", "soldout", "discontinued")) else 1
    return {"price": price, "currency": str(o.get("priceCurrency") or "").upper()[:3], "in_stock": stock}


def parse_product(html: str, url: str) -> dict[str, Any]:
    """Everything the page says about its product. Missing fields are left out."""
    c = _Collector()
    try:
        c.feed(html)
    except Exception:  # noqa: BLE001  (broken markup: keep what was read)
        pass
    out: dict[str, Any] = {}
    product: dict[str, Any] | None = None
    for raw in c.ld:
        try:
            data = json.loads(raw.strip().rstrip(";"))
        except ValueError:
            continue
        for d in _walk(data):
            if _types(d) & {"Product", "ProductGroup", "IndividualProduct", "ProductModel"}:
                product = d
                break
        if product:
            break
    if product:
        out["name"] = _text(product.get("name"))
        out["brand"] = _text(product.get("brand"))
        out["image_url"] = _image(product.get("image"))
        out["description"] = _text(product.get("description"))[:600]
        out["model"] = _text(product.get("mpn") or product.get("model") or product.get("sku"))
        rating = product.get("aggregateRating")
        if isinstance(rating, dict):
            out["rating"] = parse_price(rating.get("ratingValue"))
            n = parse_price(rating.get("reviewCount") or rating.get("ratingCount"))
            out["rating_count"] = int(n) if n else None
        offers = product.get("offers")
        if offers is None and product.get("hasVariant"):
            offers = _first(product["hasVariant"]).get("offers") if isinstance(_first(product["hasVariant"]), dict) else None
        out.update({k: v for k, v in _offer(offers).items() if v not in (None, "")})
        props = product.get("additionalProperty")
        if isinstance(props, list):
            specs = [[_text(p.get("name")), _text(p.get("value"))] for p in props if isinstance(p, dict)]
            out["specs"] = [s for s in specs if s[0] and s[1]][:30]
    m = c.meta
    out.setdefault("name", "")
    if not out["name"]:
        out["name"] = m.get("og:title") or m.get("twitter:title") or c.title.strip()
    if not out.get("image_url"):
        out["image_url"] = m.get("og:image") or m.get("og:image:secure_url") or m.get("twitter:image") or ""
    if out.get("price") is None:
        for k in ("product:price:amount", "og:price:amount", "product:sale_price:amount", "price"):
            p = parse_price(m.get(k) or (c.itemprop.get(k) if k == "price" else None))
            if p:
                out["price"] = p
                out["currency"] = (m.get("product:price:currency") or m.get("og:price:currency")
                                   or c.itemprop.get("pricecurrency") or out.get("currency") or "").upper()[:3]
                break
    if out.get("price") is None and "amazon." in domain_of(url):
        hit = re.search(r'"priceAmount"\s*:\s*([\d.]+)', html) or \
            re.search(r'class="a-price-whole">([\d,]+)', html)
        if hit:
            out["price"] = parse_price(hit.group(1))
            out.setdefault("currency", "INR" if domain_of(url).endswith(".in") else "")
        if not out.get("image_url"):
            hit = re.search(r'data-old-hires="(https://[^"]+)"', html)
            if hit:
                out["image_url"] = hit.group(1)
    mrp = re.search(r'"(?:listPrice|mrp|maximumRetailPrice)"\s*:\s*"?([\d,.]+)', html)
    if mrp and out.get("price"):
        v = parse_price(mrp.group(1))
        if v and v > out["price"]:
            out["mrp"] = v
    if not out.get("brand"):
        out["brand"] = m.get("product:brand") or m.get("og:brand") or ""
    name = re.sub(r"\s+", " ", out.get("name") or "").strip()
    for tail in (r"\s*[:|\-–]\s*(Amazon\.in|Amazon\.com|Flipkart\.com|Croma|Buy .*)$", r"^Buy\s+"):
        name = re.sub(tail, "", name, flags=re.I)
    out["name"] = name[:200]
    if out.get("image_url"):
        out["image_url"] = urljoin(url, out["image_url"])
    out["url"] = clean_url(urljoin(url, c.canonical)) if c.canonical.startswith(("http", "/")) else clean_url(url)
    if domain_of(out["url"]) != domain_of(url):
        out["url"] = clean_url(url)
    out["seller"] = seller_for(url)
    out["domain"] = domain_of(url)
    return {k: v for k, v in out.items() if v not in (None, "", [])}


def read_link(url: str, allow_private: bool = False, client: httpx.Client | None = None) -> dict[str, Any]:
    url = clean_url(url)
    final, ctype, body = fetch(url, accept="text/html,application/xhtml+xml,*/*;q=0.8", limit=PAGE_MAX,
                               allow_private=allow_private, client=client)
    if "html" not in ctype and not body.lstrip()[:20].lower().startswith((b"<!doctype", b"<html")):
        raise Invalid("That link isn't a web page.")
    m = re.search(rb'charset=["\']?([\w-]+)', body[:2000])
    enc = (re.search(r"charset=([\w-]+)", ctype) or m)
    try:
        html = body.decode(enc.group(1).decode() if enc and isinstance(enc.group(1), bytes) else
                           (enc.group(1) if enc else "utf-8"), errors="replace")
    except LookupError:
        html = body.decode("utf-8", errors="replace")
    got = parse_product(html, final)
    if not got.get("name") and got.get("price") is None:
        raise Invalid("Couldn't find a product on that page.")
    return got


# ---------------------------------------------------------------------------- pictures

def fetch_image(url: str, allow_private: bool = False, client: httpx.Client | None = None) -> bytes:
    if url.startswith("data:"):
        raise Invalid("Send pictures as a link or as image_base64.")
    _, ctype, body = fetch(url, accept="image/avif,image/webp,image/png,image/jpeg,image/*;q=0.8", limit=IMAGE_MAX,
                           allow_private=allow_private, client=client)
    if ctype and not ctype.startswith("image/") and "octet-stream" not in ctype:
        raise Invalid("That link isn't a picture.")
    return body


def to_webp(raw: bytes, size: int = 900) -> bytes:
    """Any raster picture → a WebP no larger than `size` px, with metadata dropped. SVG is refused."""
    from PIL import Image, ImageOps  # noqa: PLC0415

    if raw.lstrip()[:5] in (b"<?xml", b"<svg ") or b"<svg" in raw[:400]:
        raise Invalid("SVG pictures aren't accepted; send a PNG, JPEG or WebP.")
    Image.MAX_IMAGE_PIXELS = 60_000_000
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception as e:  # noqa: BLE001
        raise Invalid("That isn't a picture SmartShop can read.") from e
    im = ImageOps.exif_transpose(im)
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGBA" if "transparency" in im.info or im.mode in ("LA", "P") else "RGB")
    im.thumbnail((size, size))
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=86, method=4)
    return buf.getvalue()
