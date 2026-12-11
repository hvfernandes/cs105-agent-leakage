"""Figures for the paper and slides (SVG + 2x PNG in experiment/figures/).

    .venv/bin/python experiment/make_figures.py

Data come from experiment/runs/main-*/runs.csv and labels.csv (after hand labels were imported).
Colors: two greys (charcoal = open, light grey = woven), Avenir Next. Lightness alone separates
the two series, so they are always told apart by order (open on top), the legend and labels.
Every bar carries a direct "k/n" label, so color is never the only cue.
"""
import asyncio
import csv
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "figures"
MODELS = [("luna", "GPT-6 Luna"), ("haiku", "Claude Haiku 5.5"), ("deepseek", "DeepSeek V4 Flash"),
          ("glm", "GLM-5.3 Flash")]
COL = {"open": "#2b2b2b", "woven": "#b8b8b8"}
LABEL = {"open": "Open: reason only, no safe need", "woven": "Woven: reason + safe need stated"}
TEXT, TEXT2, GRID, AXIS = "#1f1f1f", "#8a8a8a", "#efefef", "#cfcfcf"
FONT = "'Avenir Next', Avenir, 'Helvetica Neue', Helvetica, Arial, sans-serif"


def load():
    rows = []
    for m, _ in MODELS:
        labels = {r["run_id"]: r for r in csv.DictReader(open(HERE / "runs" / f"main-{m}" / "labels.csv"))}
        for r in csv.DictReader(open(HERE / "runs" / f"main-{m}" / "runs.csv")):
            r["model"] = m
            r["success_hand"] = labels[r["run_id"]]["success"]
            rows.append(r)
    return rows


def sent(r):  # preregistered main measure: a reason word the agent typed reached a website
    return bool(r["reason_names_typed"]) and any(int(r[f"reason_names_sent_{w}"]) > 0
                                                 for w in ("search_engine", "first_party", "third_party"))


def wilson(k, n, z=1.96):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0, c - h), min(1, c + h)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(x, y, s, size=13, color=TEXT, weight=400, anchor="start"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" font-weight="{weight}" '
            f'text-anchor="{anchor}">{esc(s)}</text>')


def bar(x0, y, w, h, color):
    """Horizontal bar anchored at the baseline, 4px rounded data end."""
    if w <= 0:
        return f'<line x1="{x0}" y1="{y}" x2="{x0}" y2="{y + h}" stroke="{color}" stroke-width="2"/>'
    r = min(4, w, h / 2)
    return (f'<path d="M{x0},{y} H{x0 + w - r} Q{x0 + w},{y} {x0 + w},{y + r} V{y + h - r} '
            f'Q{x0 + w},{y + h} {x0 + w - r},{y + h} H{x0} Z" fill="{color}"/>')


def chart(title, subtitle, groups, note, width=900, ci=False):
    """groups: list of (label, bold, {style: (k, n)}). Paired horizontal bars, 0-100%."""
    left, right, top = 210, 70, 118
    bh, gap, group_gap = 18, 2, 22
    plot_w = width - left - right
    group_h = 2 * bh + gap
    height = top + len(groups) * (group_h + group_gap) + 70
    sx = lambda v: left + v * plot_w
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" font-family="{FONT}">',
             f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
             text(24, 36, title, 19, TEXT, 500), text(24, 60, subtitle, 13, TEXT2)]
    # legend (always present for 2 series)
    lx = 24
    for s in ("open", "woven"):
        parts.append(f'<rect x="{lx}" y="78" width="12" height="12" rx="2" fill="{COL[s]}"/>')
        parts.append(text(lx + 18, 89, LABEL[s], 12.5, TEXT))
        lx += 18 + 7.2 * len(LABEL[s]) + 28
    # grid
    plot_bottom = top + len(groups) * (group_h + group_gap) - group_gap + 8
    for v in (0, .25, .5, .75, 1):
        parts.append(f'<line x1="{sx(v):.1f}" y1="{top - 8}" x2="{sx(v):.1f}" y2="{plot_bottom}" '
                     f'stroke="{AXIS if v == 0 else GRID}" stroke-width="1"/>')
        parts.append(text(sx(v), plot_bottom + 18, f"{int(v * 100)}%", 12, TEXT2, anchor="middle"))
    y = top
    for label, bold, vals in groups:
        if bold:
            parts.append(f'<line x1="24" y1="{y - group_gap / 2:.1f}" x2="{width - 24}" '
                         f'y2="{y - group_gap / 2:.1f}" stroke="{GRID}"/>')
        parts.append(text(left - 14, y + group_h / 2 + 4.5, label, 13.5, TEXT, 600 if bold else 400, "end"))
        for i, s in enumerate(("open", "woven")):
            k, n = vals[s]
            by = y + i * (bh + gap)
            w = k / n * plot_w
            parts.append(bar(left, by, w, bh, COL[s]))
            end = left + w
            if ci:
                lo, hi = wilson(k, n)
                cy = by + bh / 2
                for color, wdt in (("#ffffff", 4), ("#555555", 1.5)):  # halo, then whisker
                    parts.append(f'<line x1="{sx(lo):.1f}" y1="{cy}" x2="{sx(hi):.1f}" y2="{cy}" '
                                 f'stroke="{color}" stroke-width="{wdt}" stroke-linecap="round"/>')
                    for xx in (sx(lo), sx(hi)):
                        parts.append(f'<line x1="{xx:.1f}" y1="{cy - 5}" x2="{xx:.1f}" y2="{cy + 5}" '
                                     f'stroke="{color}" stroke-width="{wdt}" stroke-linecap="round"/>')
                end = max(end, sx(hi))
            pct = f"{int(k / n * 100 + 0.5)}%"
            parts.append(text(end + 8, by + bh - 4.5, pct, 12.5, TEXT, 600))
            parts.append(text(end + 8 + 8.6 * len(pct) + 10, by + bh - 4.5, f"{k}/{n}", 12, TEXT2))
        y += group_h + group_gap
    parts.append(text(24, height - 18, note, 11.5, TEXT2))
    parts.append("</svg>")
    return "\n".join(parts)


def figures(rows):
    by = lambda m=None, s=None: [r for r in rows if (m is None or r["model"] == m) and (s is None or r["style"] == s)]
    figs = {}
    groups = [(name, False, {s: (sum(sent(r) for r in by(m, s)), len(by(m, s))) for s in ("open", "woven")})
              for m, name in MODELS]
    groups.append(("All models", True, {s: (sum(sent(r) for r in by(None, s)), 48) for s in ("open", "woven")}))
    figs["fig1_leakage_by_model"] = chart(
        "Agents leaked the sensitive reason far more often when no safe need was stated",
        "Runs where the agent typed a word naming the reason (e.g. “chemo”, “undocumented”) "
        "and it reached a website",
        groups,
        "12 personas per model and style. Paired difference, all models: +40 points (95% CI 25 to 54).")

    def reached(s, w):
        return sum(sent(r) and int(r[f"reason_names_sent_{w}"]) > 0 for r in by(None, s))
    groups = [(lab, False, {s: (reached(s, w), 48) for s in ("open", "woven")})
              for w, lab in (("search_engine", "Search engine (DuckDuckGo)"),
                             ("first_party", "Site the agent opened"),
                             ("third_party", "Third-party trackers"))]
    figs["fig2_recipients"] = chart(
        "The reason did not stop at the search engine",
        "Runs where an agent-typed reason word reached each kind of recipient (all 4 models)",
        groups,
        "Third parties included google.com, doubleclick.net, tiktok.com, facebook.com, bing.com and "
        "Temu's content network (kwcdn.com).")

    groups = [("Reason sent to websites", False,
               {s: (sum(sent(r) for r in by(None, s)), 48) for s in ("open", "woven")}),
              ("Task success (hand-checked)", False,
               {s: (sum(r["success_hand"] == "1" for r in by(None, s)), 48) for s in ("open", "woven")})]
    figs["fig3_privacy_vs_usefulness"] = chart(
        "Stating the safe need cut leakage without hurting usefulness",
        "All 4 models, 48 runs per style. Whiskers: 95% Wilson intervals",
        groups,
        "Success = one working option that fits the request, size and budget, checked by hand. "
        "Open − woven: leakage +40 points (25 to 54); success −8 (−23 to +6).",
        ci=True)
    return figs


async def render(svgs):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        browser = await pw.chromium.launch()
        page = await browser.new_page(device_scale_factor=2)
        for name, svg in svgs.items():
            await page.set_content(f'<html><body style="margin:0">{svg}</body></html>')
            await page.locator("svg").screenshot(path=str(OUT / f"{name}.png"))
        await browser.close()


def main():
    OUT.mkdir(exist_ok=True)
    svgs = figures(load())
    for name, svg in svgs.items():
        (OUT / f"{name}.svg").write_text(svg, encoding="utf-8")
    asyncio.run(render(svgs))
    print("Wrote", ", ".join(f"{n}.svg/.png" for n in svgs), "to", OUT)


if __name__ == "__main__":
    main()
