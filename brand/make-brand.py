"""SmartShop's mark: a marigold price tag with two price bars, on warm near-black. Writes every size."""
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
INK, TAG, DARK = (18, 17, 15), (255, 176, 46), (30, 20, 3)
SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><rect width="64" height="64" rx="14" fill="#12110F"/>
<g transform="rotate(-38 32 32)"><path d="M14 22a4 4 0 0 1 4-4h20l12 14-12 14H18a4 4 0 0 1-4-4z" fill="#FFB02E"/>
<circle cx="40" cy="32" r="3.4" fill="#12110F"/><rect x="19" y="27" width="13" height="3.4" rx="1.7" fill="#1E1403"/>
<rect x="19" y="34" width="9" height="3.4" rx="1.7" fill="#1E1403"/></g></svg>"""


def draw(size: int, rounded: bool = True) -> Image.Image:
    S = 1024
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if rounded:
        d.rounded_rectangle((0, 0, S - 1, S - 1), 230, fill=INK)
    else:
        d.rectangle((0, 0, S, S), fill=INK)
    tag = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    t = ImageDraw.Draw(tag)
    u = S / 64
    t.rounded_rectangle((14 * u, 18 * u, 40 * u, 46 * u), 4 * u, fill=TAG)
    t.polygon([(36 * u, 18 * u), (38 * u, 18 * u), (50 * u, 32 * u), (38 * u, 46 * u), (36 * u, 46 * u)], fill=TAG)
    t.ellipse((36.6 * u, 28.6 * u, 43.4 * u, 35.4 * u), fill=INK)
    t.rounded_rectangle((19 * u, 27 * u, 32 * u, 30.4 * u), 1.7 * u, fill=DARK)
    t.rounded_rectangle((19 * u, 34 * u, 28 * u, 37.4 * u), 1.7 * u, fill=DARK)
    tag = tag.rotate(38, resample=Image.BICUBIC, center=(S / 2, S / 2))
    im.alpha_composite(tag)
    return im.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    big = draw(1024)
    (ROOT / "brand").mkdir(exist_ok=True)
    big.save(ROOT / "brand/smartshop-icon-1024.png")
    (ROOT / "brand/smartshop-icon.svg").write_text(SVG)
    for web in ("app", "landing"):
        out = ROOT / "smartshop_server/web" / web
        out.mkdir(parents=True, exist_ok=True)
        draw(256).save(out / "icon-256.png")
        draw(64).save(out / "favicon.png")
        draw(180, rounded=False).convert("RGB").save(out / "apple-touch-icon.png")
        (out / "icon.svg").write_text(SVG)
    print("ok")
