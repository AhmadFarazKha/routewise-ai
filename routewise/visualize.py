"""Pillow-only charts + CLI capture. Every number drawn comes from the
real evaluation run passed in by the CLI."""
from __future__ import annotations

from PIL import Image, ImageDraw, ImageFont

_FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
BG = (18, 22, 30)
TEXT = (240, 244, 248)
MUTED = (180, 190, 200)
GREEN = (74, 222, 128)
BLUE = (56, 189, 248)
AMBER = (251, 191, 36)
RED = (248, 113, 113)
PURPLE = (192, 132, 252)
TEAL = (45, 212, 191)


def font(size: int):
    for p in _FONT_PATHS:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _canvas(w=920, h=560, title=""):
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.text((24, 16), title, fill=TEXT, font=font(19))
    return img, d


def strategy_chart(strategies: dict):
    """Total cost (bars) with mean quality annotated, per strategy."""
    img, d = _canvas(title="Total cost vs mean quality by strategy "
                           "(synthetic workload)")
    rows = [("always premium", strategies["always_premium"], RED),
            ("always standard", strategies["always_standard"], AMBER),
            ("RouteWise", strategies["routewise"], GREEN),
            ("always cheap", strategies["always_cheap"], BLUE)]
    peak = max(r[1]["total_cost_usd"] for r in rows) or 1
    for i, (label, s, colour) in enumerate(rows):
        y = 80 + i * 100
        d.text((40, y), label, fill=TEXT, font=font(17))
        d.rectangle([230, y, 230 + s["total_cost_usd"] / peak * 430, y + 30],
                    fill=colour)
        d.text((240 + s["total_cost_usd"] / peak * 430, y + 3),
               f"${s['total_cost_usd']:.2f}", fill=colour, font=font(17))
        d.text((230, y + 40),
               f"mean quality {s['mean_quality']:.3f}   success "
               f"{s['success_rate']:.1%}   p95 {s['p95_latency_ms']:.0f} ms",
               fill=MUTED, font=font(15))
    d.text((40, 522), "same 600 synthetic requests, paired noise; "
                      "tier assumptions in routewise/tiers.py",
           fill=MUTED, font=font(14))
    return img


def distribution_chart(distribution: dict, total: int):
    img, d = _canvas(title="Where RouteWise sent the traffic (synthetic)")
    colours = {"cheap": BLUE, "standard": AMBER, "premium": PURPLE}
    for i, tier in enumerate(("cheap", "standard", "premium")):
        n = distribution.get(tier, 0)
        y = 90 + i * 110
        d.text((40, y), tier, fill=TEXT, font=font(18))
        d.rectangle([200, y, 200 + n / total * 500, y + 36],
                    fill=colours[tier])
        d.text((210 + n / total * 500, y + 5), f"{n} ({n / total:.0%})",
               fill=colours[tier], font=font(18))
    d.text((40, 522), "high-risk requests always premium + human review",
           fill=MUTED, font=font(14))
    return img


def language_chart(per_language: dict):
    img, d = _canvas(title="Mean quality by language: RouteWise vs "
                           "always-cheap (synthetic)")
    langs = sorted(per_language)
    for i, lang in enumerate(langs):
        row = per_language[lang]
        y = 76 + i * 118
        d.text((40, y), f"{lang} (n={row['requests']})", fill=TEXT,
               font=font(16))
        for j, (label, value, colour) in enumerate([
                ("RouteWise", row["routewise_quality"], GREEN),
                ("always cheap", row["always_cheap_quality"], BLUE)]):
            yy = y + 28 + j * 34
            d.text((60, yy), label, fill=MUTED, font=font(14))
            d.rectangle([200, yy, 200 + value * 500, yy + 22], fill=colour)
            d.text((210 + value * 500, yy), f"{value:.3f}", fill=colour,
                   font=font(15))
    d.text((40, 522), "cheap tiers lose most on Urdu / Roman Urdu — "
                      "the router prices that in", fill=MUTED, font=font(14))
    return img


def cli_capture(lines: list, width: int = 1040):
    lh = 24
    img = Image.new("RGB", (width, lh * len(lines) + 36), (12, 15, 20))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, width, 30], fill=(30, 36, 46))
    d.text((12, 6), "routewise — demo run (real output)",
           fill=(200, 210, 220), font=font(15))
    for i, line in enumerate(lines):
        colour = AMBER if line.startswith("$") else (215, 224, 232)
        d.text((14, 38 + i * lh), line, fill=colour, font=font(15))
    return img
