#!/usr/bin/env python3
"""Render FORMA — Human-Crafted Developer Portfolio SVG cards for GitHub README.

Color system:
  Warm Ivory       #F4F0E8
  Charcoal         #202522
  Forest Green     #315B4C
  Muted Sage       #A8B9A5
  Burnt Terracotta #C47758

Reads real metrics from data/contributions.json and data/repos.json.
Produces GitHub-safe SVGs (no <script>, no external hrefs, reduced-motion support,
frame-0 visibility even when embedded in <img> tags).
"""
import base64
import html
import json
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
CARDS_DIR = ROOT / "cards"
PREVIEW_DIR = ROOT / "preview"

# FORMA Palette
IVORY = "#F4F0E8"
IVORY_DEEP = "#EAE4D8"
CHARCOAL = "#202522"
FOREST = "#315B4C"
FOREST_DEEP = "#1D3B30"
SAGE = "#A8B9A5"
SAGE_DARK = "#5E7560"
SAGE_LIGHT = "#D5DFD2"
TERRACOTTA = "#C47758"
MUTED = "#5A605B"
RULE = "#D6CFC1"
EMPTY_CELL = "#E5DFD3"

STATIC = os.getenv("STATIC") == "1"


def esc(value):
    return html.escape(str(value), quote=True)


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default


def wrap_text(text, max_chars, max_lines=3):
    """Wrap text cleanly on word boundaries without breaking words mid-letter."""
    text = " ".join(str(text or "").split())
    if not text:
        return []
    words = text.split(" ")
    lines = []
    cur = ""
    for word in words:
        if not cur:
            cur = word
        elif len(cur) + 1 + len(word) <= max_chars:
            cur += " " + word
        else:
            lines.append(cur)
            cur = word
            if len(lines) == max_lines - 1:
                break
    consumed = sum(len(line.split(" ")) for line in lines)
    if cur:
        if len(lines) == max_lines - 1 and consumed + 1 < len(words):
            tail = " ".join(words[consumed:])
            cur = tail[: max(0, max_chars - 1)].rstrip() + "…" if len(tail) > max_chars else tail
        lines.append(cur)
    return [
        (line[: max(0, max_chars - 1)].rstrip() + "…") if len(line) > max_chars else line
        for line in lines[:max_lines]
    ]


def wrap_repo_name(name, max_chars=26, max_lines=2):
    """Wrap repository names cleanly at '-' and '_' boundaries."""
    parts = [p for p in re.split(r"([-_])", str(name or "")) if p]
    lines = []
    cur = ""
    for part in parts:
        if cur and len(cur) + len(part) > max_chars:
            lines.append(cur)
            cur = part
            if len(lines) == max_lines:
                break
        else:
            cur += part
    if len(lines) < max_lines and cur:
        lines.append(cur)
    elif len(lines) == max_lines and cur:
        last = lines[-1]
        if len(last) >= max_chars:
            lines[-1] = last[: max_chars - 1] + "…"
    return [line[: max_chars - 1] + "…" if len(line) > max_chars else line for line in lines]


def subset_font(key, path, family):
    from fontTools.ttLib import TTFont

    f = TTFont(path)
    names = f["name"].names
    fam = [x.toUnicode() for x in names if x.nameID == 1]
    sub = [x.toUnicode() for x in names if x.nameID == 2]
    italic = bool(f["OS/2"].fsSelection & 1) or bool(f["post"].italicAngle)
    if (
        family not in fam
        or f["OS/2"].usWeightClass != 400
        or italic
        or not any(x.lower() in ("book", "regular") for x in sub)
    ):
        raise RuntimeError(f"Wrong font metadata {path}: {fam}/{sub}")
    out = CARDS_DIR / f"{key}.woff"
    chars = (
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
        "0123456789 .,;:!?@#&%+-_()/|[]{}'’“”\"<>~*\\/"
        "éèêàùçÉÀ•·—–→★…₹"
    )
    unicodes = ",".join(f"U+{ord(ch):04X}" for ch in sorted(set(chars)))
    subprocess.run(
        [
            "pyftsubset",
            path,
            "--output-file=" + str(out),
            "--flavor=woff",
            "--unicodes=" + unicodes,
            "--layout-features=*",
            "--name-IDs=*",
            "--name-languages=*",
        ],
        check=True,
    )
    return "data:font/woff;base64," + base64.b64encode(out.read_bytes()).decode()


def load_fonts():
    specs = [
        ("serif", "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf", "DejaVu Serif"),
        ("sans", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVu Sans"),
        ("mono", "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "DejaVu Sans Mono"),
    ]
    out = {}
    can_subset = False
    try:
        import fontTools  # noqa: F401

        can_subset = True
    except ImportError:
        can_subset = False

    for key, path, family in specs:
        existing = CARDS_DIR / f"{key}.woff"
        if can_subset and Path(path).exists():
            out[key] = subset_font(key, path, family)
        elif existing.exists():
            out[key] = "data:font/woff;base64," + base64.b64encode(existing.read_bytes()).decode()
        else:
            raise RuntimeError(f"Missing fontTools and prebuilt font {existing}")
    return out


def style_block(fonts, font_keys=("serif", "sans", "mono")):
    face_map = {
        "serif": ("S", "S,Georgia,serif", ".s"),
        "sans": ("B", "B,-apple-system,BlinkMacSystemFont,sans-serif", ".b"),
        "mono": ("M", "M,ui-monospace,SFMono-Regular,monospace", ".m"),
    }
    rules = []
    for k in font_keys:
        short, stack, cls = face_map[k]
        rules.append(f"@font-face{{font-family:{short};src:url('{fonts[k]}')}}")
        rules.append(f"{cls}{{font-family:{stack}}}")
    if not STATIC:
        rules += [
            "@keyframes breathe{0%,100%{opacity:1}50%{opacity:.6}}",
            "@keyframes nudge{0%,80%,100%{transform:translateX(0)}88%{transform:translateX(3px)}94%{transform:translateX(0)}}",
            "@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}",
        ]
    return "".join(rules)


def svg_open(w, h, fonts=None, bg=IVORY, radius=0, title=None, decorative=False, font_keys=("serif", "sans", "mono")):
    rx = f' rx="{radius}"' if radius else ""
    if decorative:
        a11y = ' aria-hidden="true"'
        title_el = ""
    else:
        a11y = ' role="img" aria-labelledby="svg-title"'
        title_el = f'<title id="svg-title">{esc(title or "Profile card")}</title>'
    style_el = f"<style><![CDATA[{style_block(fonts, font_keys)}]]></style>" if (font_keys and fonts) else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"{a11y}>'
        f"{title_el}"
        f"{style_el}"
        f'<rect width="{w}" height="{h}"{rx} fill="{bg}"/>'
    )


def sample_badge(sample, x=748, y=14):
    if not sample:
        return ""
    return (
        f'<rect x="{x}" y="{y}" width="128" height="22" rx="11" fill="{TERRACOTTA}"/>'
        f'<text x="{x + 64}" y="{y + 15}" text-anchor="middle" class="m" font-size="10" fill="{IVORY}">SAMPLE DATA</text>'
    )


def get_recent_total(contrib):
    recent = contrib.get("recent_days") or []
    if recent:
        return sum(int(x.get("count", 0)) for x in recent)
    return int(contrib.get("year_total", 0))


def detect_repo_techs(repo_data):
    """Detect ONLY verified technologies from repo language + description."""
    text = f"{repo_data.get('name', '')} {repo_data.get('language', '')} {repo_data.get('description', '')}".lower()
    techs = []
    checks = [
        ("python", "python"),
        ("sql", "sql"),
        ("pandas", "pandas"),
        ("numpy", "numpy"),
        ("excel", "excel"),
        ("matplotlib", "matplotlib"),
        ("seaborn", "seaborn"),
        ("power bi", "powerbi"),
        ("powerbi", "powerbi"),
    ]
    for needle, key in checks:
        if needle in text and key not in techs:
            techs.append(key)
    return techs[:4]


def mini_tech_icon(key, x, y):
    """Draw a restrained 14x14 vector logo mark at (x, y) inside project cards."""
    paths = {
        "python": (
            '<path fill="#3776AB" d="M11.9 2C7.8 2 8.1 3.8 8.1 3.8v1.9h4v.6H6.5S3 5.9 3 10.1s3 4 3 4h1.8v-2s-.1-3 3-3h5.1s2.9.1 2.9-2.8V4.8S19.2 2 11.9 2z"/>'
            '<path fill="#D4A63A" d="M12.1 22c4.1 0 3.8-1.8 3.8-1.8v-1.9h-4v-.6h5.6S21 18.1 21 13.9s-3-4-3-4h-1.8v2s.1 3-3 3H8.1s-2.9-.1-2.9 2.8v1.5S4.8 22 12.1 22z"/>'
        ),
        "sql": (
            f'<ellipse cx="12" cy="6" rx="7.5" ry="3" fill="none" stroke="{FOREST}" stroke-width="2"/>'
            f'<path fill="none" stroke="{FOREST}" stroke-width="2" d="M4.5 6v12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3V6"/>'
            f'<path fill="none" stroke="{FOREST}" stroke-width="2" d="M4.5 12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3"/>'
        ),
        "pandas": (
            '<rect x="5" y="3" width="3" height="6" rx="1" fill="#150458"/>'
            '<rect x="5" y="10.5" width="3" height="3" rx="0.8" fill="#D4A63A"/>'
            '<rect x="5" y="15" width="3" height="6" rx="1" fill="#150458"/>'
            '<rect x="10.5" y="2" width="3" height="14" rx="1" fill="#150458"/>'
            '<rect x="16" y="3" width="3" height="6" rx="1" fill="#150458"/>'
            f'<rect x="16" y="10.5" width="3" height="3" rx="0.8" fill="{TERRACOTTA}"/>'
            '<rect x="16" y="15" width="3" height="6" rx="1" fill="#150458"/>'
        ),
        "numpy": (
            '<path fill="#4D77CF" d="M12 2L3.5 6.8v10.4L12 22l8.5-4.8V6.8L12 2z"/>'
            '<path fill="#4DABCF" d="M12 10.6L6.8 7.6 12 4.5l5.2 3.1-5.2 3z"/>'
        ),
        "excel": (
            '<rect x="3" y="4" width="18" height="16" rx="2" fill="#217346"/>'
            f'<path fill="none" stroke="{IVORY}" stroke-width="2.2" stroke-linecap="round" d="M7.5 8.5l5 7M12.5 8.5l-5 7"/>'
        ),
        "matplotlib": (
            f'<circle cx="12" cy="12" r="9" fill="{IVORY}" stroke="{FOREST}" stroke-width="1.8"/>'
            f'<path fill="{TERRACOTTA}" d="M12 12L12 4.5A7.5 7.5 0 0 1 18.8 8.8Z"/>'
            f'<path fill="{FOREST}" d="M12 12L18.8 8.8A7.5 7.5 0 0 1 15.5 18.6Z"/>'
            f'<path fill="{SAGE}" d="M12 12L15.5 18.6A7.5 7.5 0 0 1 5.2 14.5Z"/>'
        ),
        "seaborn": (
            '<path fill="#4C72B0" fill-opacity="0.35" stroke="#4C72B0" stroke-width="1.8" d="M3 17c2.5-6 5-9 9-9s6.5 3 9 9Z"/>'
            f'<path fill="none" stroke="{TERRACOTTA}" stroke-width="1.8" d="M3 18c2-3.5 4.5-6 8.5-6s6 2.5 9.5 6"/>'
        ),
        "powerbi": (
            '<rect x="4" y="12.5" width="4.2" height="8.5" rx="1" fill="#B88B1D"/>'
            '<rect x="9.9" y="8" width="4.2" height="13" rx="1" fill="#D4A63A"/>'
            '<rect x="15.8" y="3" width="4.2" height="18" rx="1" fill="#E8C252"/>'
        ),
    }
    body = paths.get(key)
    if not body:
        return ""
    return f'<g transform="translate({x},{y}) scale(0.62)">{body}</g>'


def render_hero(contrib, repos, fonts):
    """Two-column FORMA editorial hero with subtle frosted glass and portrait-ready placeholder."""
    year = contrib.get("year", date.today().year)
    recent_total = get_recent_total(contrib)
    pub_repos = int(repos.get("public_repos", 0))
    title = (
        f"Gajanan Harinarayan Raje — TYBCA student focused on data analytics, "
        f"business intelligence, and web development ({pub_repos} public repos, {recent_total} contributions in last 12 months)"
    )
    dot_anim = "" if STATIC else ' style="animation:breathe 3.4s ease-in-out infinite"'

    out = [
        svg_open(900, 392, fonts, title=title, font_keys=("serif", "sans", "mono")),
        '<defs>'
        '<pattern id="paperDots" width="18" height="18" patternUnits="userSpaceOnUse">'
        f'<circle cx="2" cy="2" r="0.8" fill="{SAGE}" fill-opacity="0.32"/>'
        '</pattern>'
        f'<linearGradient id="portraitWash" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{SAGE_LIGHT}" stop-opacity="0.85"/>'
        f'<stop offset="55%" stop-color="{IVORY_DEEP}" stop-opacity="0.9"/>'
        f'<stop offset="100%" stop-color="{TERRACOTTA}" stop-opacity="0.22"/>'
        '</linearGradient>'
        '</defs>',
        # Outer warm ivory sheet & subtle dot paper texture
        f'<rect x="1" y="1" width="898" height="390" rx="16" fill="{IVORY}" stroke="{RULE}" stroke-width="1.2"/>',
        '<rect x="2" y="2" width="896" height="388" rx="15" fill="url(#paperDots)"/>',
        # Top editorial hairline accent (Forest Green + Terracotta + Sage)
        f'<line x1="44" y1="30" x2="544" y2="30" stroke="{RULE}" stroke-width="1"/>',
        f'<circle cx="48" cy="54" r="3.5" fill="{TERRACOTTA}"{dot_anim}/>',
        f'<text x="60" y="58" class="m" font-size="10.5" fill="{FOREST}" letter-spacing="1.2">FORMA  ·  PORTFOLIO  ·  {year}</text>',
        # Left column: Serif name & restrained editorial hierarchy
        f'<text x="44" y="128" class="s" font-size="52" fill="{CHARCOAL}">Gajanan</text>',
        f'<text x="44" y="182" class="s" font-size="40" fill="{FOREST}">Harinarayan Raje</text>',
        f'<rect x="46" y="200" width="56" height="3" rx="1.5" fill="{TERRACOTTA}"/>',
        f'<rect x="108" y="200" width="22" height="3" rx="1.5" fill="{SAGE}"/>',
        # Short human professional intro
        f'<text x="46" y="236" class="b" font-size="15.5" fill="{CHARCOAL}">TYBCA student working with data, dashboards, and Python.</text>',
        f'<text x="46" y="260" class="b" font-size="14" fill="{MUTED}">Turning raw datasets into clear, honest insights and</text>',
        f'<text x="46" y="280" class="b" font-size="14" fill="{MUTED}">practical tools — built carefully and documented publicly.</text>',
        # Frosted-glass metadata strip
        f'<rect x="44" y="306" width="500" height="52" rx="10" fill="#FFFFFF" fill-opacity="0.54" stroke="{SAGE}" stroke-width="1"/>',
        f'<text x="62" y="328" class="m" font-size="9.5" fill="{MUTED}">EDUCATION &amp; LOCATION</text>',
        f'<text x="62" y="346" class="b" font-size="11.5" fill="{CHARCOAL}">MGM&#x27;s College of CS &amp; IT, Nanded  ·  SRTMUN  ·  2027</text>',
        f'<line x1="426" y1="318" x2="426" y2="348" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="442" y="328" class="m" font-size="9.5" fill="{MUTED}">PUBLIC REPOS</text>',
        f'<text x="442" y="347" class="s" font-size="15" fill="{FOREST}">{pub_repos}</text>',
        # Right column: Portrait-ready editorial frame placeholder (NO invented face/photo!)
        f'<rect x="578" y="30" width="278" height="328" rx="14" fill="url(#portraitWash)" stroke="{SAGE}" stroke-width="1.2"/>',
        # Inner frosted-glass mat frame
        '<rect x="596" y="48" width="242" height="248" rx="8" fill="#FFFFFF" fill-opacity="0.46" stroke="#FFFFFF" stroke-opacity="0.85" stroke-width="1.2"/>',
        # Subtle editorial crop/registration marks
        f'<path d="M590 62v-14h14M844 62v-14h-14M590 282v14h14M844 282v14h-14" fill="none" stroke="{FOREST}" stroke-opacity="0.55" stroke-width="1.2"/>',
        # Abstract editorial painted shapes inside placeholder (NOT a face or person!)
        f'<circle cx="717" cy="148" r="56" fill="{SAGE}" fill-opacity="0.28"/>',
        f'<path d="M645 262 Q717 176 789 262 Z" fill="{TERRACOTTA}" fill-opacity="0.22"/>',
        f'<path d="M666 262 Q717 204 768 262 Z" fill="{FOREST}" fill-opacity="0.22"/>',
        f'<rect x="652" y="138" width="130" height="58" rx="8" fill="{IVORY}" fill-opacity="0.88" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="717" y="162" text-anchor="middle" class="m" font-size="10" fill="{FOREST}" letter-spacing="1.1">PORTRAIT FRAME</text>',
        f'<text x="717" y="180" text-anchor="middle" class="b" font-size="10.5" fill="{MUTED}">Photo not yet supplied</text>',
        # Caption under mat
        f'<text x="717" y="320" text-anchor="middle" class="s" font-size="13.5" fill="{CHARCOAL}">Gajanan Raje</text>',
        f'<text x="717" y="338" text-anchor="middle" class="m" font-size="9.5" fill="{MUTED}">REPLACE: assets/portrait.jpg</text>',
        sample_badge(contrib.get("sample"), x=728, y=12),
        "</svg>",
    ]
    return "".join(out)


def render_contributions(contrib, fonts):
    """Rolling 52-week heatmap in FORMA Forest Green scale (100% real data)."""
    days = contrib.get("recent_days") or contrib.get("year_days") or []
    is_rolling = bool(contrib.get("recent_days"))
    recent_total = sum(int(d.get("count", 0)) for d in days)
    year_total = int(contrib.get("year_total", 0))
    year = contrib.get("year", date.today().year)
    title = (
        f"GitHub contribution heatmap: {recent_total:,} contributions in the last 12 months ({year} YTD: {year_total:,})"
        if is_rolling
        else f"GitHub contribution heatmap: {year_total:,} contributions in {year}"
    )

    out = [
        svg_open(900, 268, fonts, title=title, font_keys=("serif", "mono")),
        f'<rect x="1" y="1" width="898" height="266" rx="14" fill="#FFFFFF" fill-opacity="0.46" stroke="{RULE}" stroke-width="1.2"/>',
        f'<rect x="1" y="1" width="898" height="266" rx="14" fill="none" stroke="#FFFFFF" stroke-opacity="0.6" stroke-width="0.8"/>',
        f'<text x="34" y="42" class="s" font-size="25" fill="{CHARCOAL}">Contribution rhythm</text>',
        f'<text x="34" y="61" class="m" font-size="10" fill="{MUTED}">'
        + (f"ROLLING 12 MONTHS  ·  {year} YTD: {year_total:,}" if is_rolling else f"CALENDAR YEAR {year}")
        + "</text>",
        f'<text x="866" y="43" text-anchor="end" class="s" font-size="24" fill="{FOREST}">{recent_total:,}</text>',
        f'<text x="866" y="60" text-anchor="end" class="m" font-size="10" fill="{MUTED}">'
        + ("contributions (last 12 mo)" if is_rolling else "contributions this year")
        + "</text>",
        f'<line x1="34" y1="74" x2="866" y2="74" stroke="{RULE}" stroke-width="1"/>',
    ]

    parsed = []
    for item in days:
        try:
            dt = date.fromisoformat(item["date"])
            parsed.append((dt, int(item.get("count", 0))))
        except (KeyError, ValueError, TypeError):
            continue
    parsed.sort(key=lambda pair: pair[0])

    if parsed:
        first_dt = parsed[0][0]
        week_start = first_dt - timedelta(days=first_dt.weekday())
        cell_size = 12
        gap = 3
        step = cell_size + gap
        origin_x = 64
        origin_y = 104

        for row, label in [(0, "Mon"), (2, "Wed"), (4, "Fri")]:
            out.append(
                f'<text x="54" y="{origin_y + row * step + 10}" text-anchor="end" class="m" font-size="9.5" fill="{MUTED}">{label}</text>'
            )

        last_label_x = -100
        seen_months = set()
        for dt, _ in parsed:
            ym = (dt.year, dt.month)
            if ym not in seen_months and dt.day <= 7:
                col = (dt - week_start).days // 7
                mx = origin_x + col * step
                if mx - last_label_x >= 34 and mx <= 838:
                    out.append(f'<text x="{mx}" y="95" class="m" font-size="10" fill="{MUTED}">{dt.strftime("%b")}</text>')
                    last_label_x = mx
                    seen_months.add(ym)

        # Forest Green heatmap scale
        for dt, count in parsed:
            col = (dt - week_start).days // 7
            row = dt.weekday()
            if col > 52:
                continue
            cx = origin_x + col * step
            cy = origin_y + row * step
            if count == 0:
                color = EMPTY_CELL
            elif count <= 2:
                color = SAGE_LIGHT
            elif count <= 5:
                color = SAGE
            elif count <= 15:
                color = FOREST
            else:
                color = FOREST_DEEP
            out.append(f'<rect x="{cx}" y="{cy}" width="{cell_size}" height="{cell_size}" rx="2.5" fill="{color}"/>')

        range_label = f"{parsed[0][0].strftime('%b %d, %Y')}  →  {parsed[-1][0].strftime('%b %d, %Y')}"
        out.append(f'<text x="64" y="238" class="m" font-size="10" fill="{MUTED}">{esc(range_label)}</text>')
        lx = 708
        out.append(f'<text x="{lx - 10}" y="238" text-anchor="end" class="m" font-size="10" fill="{MUTED}">Less</text>')
        for i, swatch in enumerate([EMPTY_CELL, SAGE_LIGHT, SAGE, FOREST, FOREST_DEEP]):
            out.append(f'<rect x="{lx + i * 16}" y="227" width="12" height="12" rx="2.5" fill="{swatch}"/>')
        out.append(f'<text x="{lx + 5 * 16 + 4}" y="238" class="m" font-size="10" fill="{MUTED}">More</text>')
    else:
        out.append(
            f'<text x="450" y="168" text-anchor="middle" class="m" font-size="13" fill="{MUTED}">'
            "No contribution history available yet.</text>"
        )

    out += [sample_badge(contrib.get("sample")), "</svg>"]
    return "".join(out)


def render_monthly(contrib, fonts):
    months = (contrib.get("months") or [])[-12:]
    if len(months) < 12:
        months = [{"month": "—", "count": 0}] * (12 - len(months)) + months
    vals = [int(m.get("count", 0)) for m in months]
    mx = max(vals + [1])
    best = max(vals) if vals else 0
    best_idx = vals.index(best) if best > 0 else -1
    total_12m = sum(vals)
    busiest = contrib.get("busiest_day") or {}
    b_date = busiest.get("date") or "—"
    b_count = int(busiest.get("count", 0))
    title = (
        f"Monthly GitHub activity: {total_12m:,} events over 12 months, "
        f"{contrib.get('active_days', 0)} active days, longest streak {contrib.get('longest_streak', 0)} days, "
        f"busiest day {b_date} ({b_count})"
    )

    out = [
        svg_open(900, 336, fonts, title=title, font_keys=("serif", "mono")),
        f'<rect x="1" y="1" width="898" height="334" rx="14" fill="#FFFFFF" fill-opacity="0.46" stroke="{RULE}" stroke-width="1.2"/>',
        f'<text x="34" y="42" class="s" font-size="25" fill="{CHARCOAL}">Monthly activity</text>',
        f'<text x="34" y="61" class="m" font-size="10" fill="{MUTED}">LAST 12 MONTHS  ·  VERIFIED GITHUB EVENTS</text>',
        f'<line x1="34" y1="74" x2="866" y2="74" stroke="{RULE}" stroke-width="1"/>',
    ]

    base_y = 264
    max_h = 150
    for frac in (0.25, 0.5, 0.75, 1.0):
        gy = base_y - max_h * frac
        out.append(
            f'<line x1="40" y1="{gy:.1f}" x2="678" y2="{gy:.1f}" stroke="{EMPTY_CELL}" stroke-width="1" stroke-dasharray="3,4"/>'
        )
    out.append(f'<line x1="40" y1="{base_y}" x2="678" y2="{base_y}" stroke="{CHARCOAL}" stroke-width="1.2"/>')

    for i, m in enumerate(months):
        v = int(m.get("count", 0))
        x = 50 + i * 52
        h = max(3, max_h * v / mx) if v > 0 else 3
        y = base_y - h
        color = FOREST if (i == best_idx and best > 0) else (CHARCOAL if v > 0 else "#DFD9CD")
        out.append(
            f'<rect x="{x}" y="{y:.1f}" width="32" height="{h:.1f}" rx="4" fill="{color}"/>'
            f'<text x="{x + 16}" y="284" text-anchor="middle" class="m" font-size="10" fill="{MUTED}">{esc(str(m.get("month", ""))[-3:])}</text>'
        )
        if v > 0:
            label_color = FOREST if i == best_idx else MUTED
            label_size = 12.5 if i == best_idx else 10
            out.append(
                f'<text x="{x + 16}" y="{max(92, y - 7):.1f}" text-anchor="middle" class="m" font-size="{label_size}" fill="{label_color}">{v}</text>'
            )

    out.append(f'<line x1="706" y1="90" x2="706" y2="304" stroke="{RULE}" stroke-width="1"/>')

    metrics = [
        ("12-MO TOTAL", total_12m, "events", FOREST),
        ("ACTIVE DAYS", int(contrib.get("active_days", 0)), "days", CHARCOAL),
        ("LONGEST STREAK", int(contrib.get("longest_streak", 0)), "days", CHARCOAL),
        ("CURRENT STREAK", int(contrib.get("current_streak", 0)), "days", TERRACOTTA if contrib.get("current_streak", 0) else MUTED),
    ]
    for i, (label, val, unit, color) in enumerate(metrics):
        my = 108 + i * 47
        out += [
            f'<text x="728" y="{my}" class="m" font-size="9.5" fill="{MUTED}">{label}</text>',
            f'<text x="728" y="{my + 23}" class="s" font-size="22" fill="{color}">{val:,}</text>',
            f'<text x="794" y="{my + 22}" class="m" font-size="10.5" fill="{MUTED}">{unit}</text>',
        ]

    out += [
        f'<line x1="728" y1="284" x2="862" y2="284" stroke="{RULE}" stroke-width="1"/>',
        f'<circle cx="732" cy="298" r="3" fill="{TERRACOTTA}"/>',
        f'<text x="742" y="301" class="m" font-size="9.5" fill="{MUTED}">BUSIEST DAY</text>',
        f'<text x="728" y="318" class="m" font-size="11.5" fill="{CHARCOAL}">{esc(b_date)}  ·  {b_count}</text>',
        sample_badge(contrib.get("sample")),
        "</svg>",
    ]
    return "".join(out)


def render_tile(kind, value, subtitle, fonts, sample=False):
    colors = {"BUILD": FOREST, "DATA": TERRACOTTA, "LEARN": SAGE_DARK}
    color = colors[kind]
    cta = {"BUILD": "VIEW REPOS", "DATA": "CONTRIBUTION LOG", "LEARN": "EXPLORE WORK"}[kind]
    v = max(0, int(value))
    title = f"{kind}: {v:,} {subtitle.lower()}"

    return "".join([
        svg_open(300, 214, fonts, title=title, font_keys=("serif", "mono")),
        f'<defs><clipPath id="tileClip-{kind}"><rect x="1" y="1" width="298" height="212" rx="14"/></clipPath></defs>',
        f'<rect x="1" y="1" width="298" height="212" rx="14" fill="#FFFFFF" fill-opacity="0.5" stroke="{RULE}" stroke-width="1.2"/>',
        f'<g clip-path="url(#tileClip-{kind})"><rect x="0" y="0" width="300" height="5" fill="{color}"/></g>',
        f'<text x="24" y="40" class="m" font-size="11.5" fill="{color}" letter-spacing="1.2">{kind}</text>',
        f'<text x="24" y="64" class="m" font-size="9.5" fill="{MUTED}">{esc(subtitle)}</text>',
        f'<text x="24" y="132" class="s" font-size="48" fill="{CHARCOAL}">{v:,}</text>',
        f'<line x1="24" y1="160" x2="276" y2="160" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="24" y="188" class="m" font-size="10.5" fill="{CHARCOAL}">{cta}</text>',
        f'<path d="M256 184h15m-4 -4l4 4 -4 4" stroke="{color}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" fill="none"'
        + ("" if STATIC else ' style="animation:nudge 4s infinite"')
        + "/>",
        sample_badge(sample, x=156, y=14),
        "</svg>",
    ])


def render_repo(repo_data, index, fonts, sample=False):
    accent_cycle = [FOREST, TERRACOTTA, SAGE_DARK, CHARCOAL, FOREST, TERRACOTTA]
    accent = accent_cycle[(index - 1) % len(accent_cycle)]

    name = repo_data.get("name", "Repository")
    desc = repo_data.get("description") or "No description provided on GitHub."
    lang = repo_data.get("language") or "Not specified"
    lang_color = repo_data.get("language_color") or FOREST
    stars = int(repo_data.get("stars", 0))
    techs = detect_repo_techs(repo_data)
    title = f"Project {index:02d}: {name} — {lang}, {stars} stars"

    title_lines = wrap_repo_name(name, max_chars=27, max_lines=2)
    desc_lines = wrap_text(desc, max_chars=52, max_lines=3)

    out = [
        svg_open(440, 228, fonts, title=title, font_keys=("serif", "sans", "mono")),
        f'<defs><clipPath id="repoClip-{index}"><rect x="1" y="1" width="438" height="226" rx="12"/></clipPath></defs>',
        f'<rect x="1" y="1" width="438" height="226" rx="12" fill="#FFFFFF" fill-opacity="0.54" stroke="{RULE}" stroke-width="1.2"/>',
        f'<g clip-path="url(#repoClip-{index})"><rect x="0" y="0" width="440" height="4" fill="{accent}"/></g>',
        f'<text x="24" y="29" class="m" font-size="10" fill="{accent}" letter-spacing="1.0">PROJECT {index:02d}</text>',
        f'<circle cx="310" cy="25" r="3.5" fill="{esc(lang_color)}"/>',
        f'<text x="320" y="29" class="m" font-size="9.5" fill="{MUTED}">{esc(lang[:18])}</text>',
        f'<line x1="24" y1="40" x2="416" y2="40" stroke="{EMPTY_CELL}" stroke-width="1"/>',
    ]

    for j, line in enumerate(title_lines):
        out.append(f'<text x="24" y="{68 + j * 23}" class="s" font-size="18.5" fill="{CHARCOAL}">{esc(line)}</text>')

    desc_start_y = 68 + len(title_lines) * 23 + 8
    for j, line in enumerate(desc_lines):
        out.append(f'<text x="24" y="{desc_start_y + j * 17}" class="b" font-size="11.8" fill="{MUTED}">{esc(line)}</text>')

    out.append(f'<line x1="24" y1="180" x2="416" y2="180" stroke="{RULE}" stroke-width="1"/>')

    # Verified mini technology logo marks
    ix = 24
    for tech in techs:
        out.append(mini_tech_icon(tech, ix, 193))
        ix += 22

    if not techs:
        out.append(f'<text x="24" y="205" class="m" font-size="10" fill="{MUTED}">{esc(lang)}</text>')

    out += [
        f'<text x="382" y="205" text-anchor="end" class="m" font-size="10.5" fill="{MUTED}">★ {stars}</text>',
        f'<path d="M398 201h14m-4 -4l4 4 -4 4" stroke="{accent}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>',
        sample_badge(sample, x=290, y=10),
        "</svg>",
    ]
    return "".join(out)


def render_divider():
    """Purely decorative FORMA hairline divider — zero embedded fonts (< 500 B)."""
    return "".join([
        svg_open(900, 24, fonts=None, bg=IVORY, decorative=True, font_keys=()),
        f'<line x1="8" y1="12" x2="420" y2="12" stroke="{RULE}" stroke-width="1"/>',
        f'<circle cx="436" cy="12" r="2.8" fill="{SAGE}"/>',
        f'<circle cx="450" cy="12" r="3" fill="{TERRACOTTA}"/>',
        f'<circle cx="464" cy="12" r="2.8" fill="{FOREST}"/>',
        f'<line x1="480" y1="12" x2="892" y2="12" stroke="{RULE}" stroke-width="1"/>',
        "</svg>",
    ])


def render_footer(contrib, fonts):
    year = contrib.get("year", date.today().year)
    title = f"Gajanan Harinarayan Raje — FORMA Portfolio, Nanded, Maharashtra, India ({year})"
    return "".join([
        svg_open(900, 118, fonts, bg=CHARCOAL, radius=14, title=title, font_keys=("serif", "mono")),
        f'<rect x="0" y="112" width="520" height="6" rx="2" fill="{FOREST}"/>',
        f'<rect x="520" y="112" width="220" height="6" fill="{SAGE}"/>',
        f'<rect x="740" y="112" width="160" height="6" rx="2" fill="{TERRACOTTA}"/>',
        f'<text x="40" y="52" class="s" font-size="24" fill="{IVORY}">Gajanan Raje</text>',
        f'<text x="40" y="76" class="m" font-size="10.5" fill="{SAGE}">FORMA  ·  Thoughtful data &amp; calm interfaces</text>',
        f'<text x="860" y="50" text-anchor="end" class="m" font-size="10.5" fill="{TERRACOTTA}">NANDED, MAHARASHTRA, INDIA</text>',
        f'<text x="860" y="76" text-anchor="end" class="m" font-size="10" fill="#B5BDB7">Human-crafted portfolio  ·  © {year}</text>',
        "</svg>",
    ])


def validate_svg(path, content):
    root = ET.parse(path).getroot()
    if re.search(r"<\s*script\b", content, re.I):
        raise RuntimeError(f"Script element found in {path}")
    for elem in root.iter():
        for k, v in elem.attrib.items():
            if k.endswith("href") and not v.startswith("data:"):
                raise RuntimeError(f"External href found in {path}: {v}")


def update_readme_repo_block(pins):
    readme_path = ROOT / "README.md"
    if not readme_path.exists():
        return
    content = readme_path.read_text(encoding="utf-8")
    start = "<!-- GENERATED_REPO_CARDS_START -->"
    end = "<!-- GENERATED_REPO_CARDS_END -->"
    if start not in content or end not in content:
        return
    if pins:
        rows = [
            f'<a href="{esc(p["url"])}"><img src="cards/repo-{i}.svg" width="49%" alt="{esc(p["name"])} repository card"/></a>'
            for i, p in enumerate(pins, 1)
        ]
        body = "\n".join(rows)
    else:
        body = "<p>No public pinned repositories found. Pin up to six on GitHub.</p>"
    replacement = f"{start}\n{body}\n{end}"
    updated = re.sub(re.escape(start) + r".*?" + re.escape(end), replacement, content, flags=re.S)
    readme_path.write_text(updated, encoding="utf-8")


def main():
    CARDS_DIR.mkdir(exist_ok=True)
    DATA_DIR.mkdir(exist_ok=True)
    contrib = load_json(DATA_DIR / "contributions.json", {"sample": True})
    repos = load_json(DATA_DIR / "repos.json", {"sample": True, "pinned": []})
    is_sample = bool(contrib.get("sample", True) or repos.get("sample", True))
    contrib["sample"] = repos["sample"] = is_sample

    fonts = load_fonts()
    recent_total = get_recent_total(contrib)

    specs = [
        ("hero.svg", render_hero(contrib, repos, fonts)),
        ("contributions.svg", render_contributions(contrib, fonts)),
        ("monthly.svg", render_monthly(contrib, fonts)),
        ("tile-build.svg", render_tile("BUILD", repos.get("public_repos", 0), "PUBLIC REPOSITORIES", fonts, sample=is_sample)),
        ("tile-data.svg", render_tile("DATA", recent_total, "CONTRIBUTIONS (12 MO)", fonts, sample=is_sample)),
        ("tile-learn.svg", render_tile("LEARN", contrib.get("active_days", 0), "ACTIVE DAYS (12 MO)", fonts, sample=is_sample)),
        ("divider.svg", render_divider()),
        ("footer.svg", render_footer(contrib, fonts)),
    ]

    pins = (repos.get("pinned") or [])[:6]
    for i, repo_data in enumerate(pins, 1):
        specs.append((f"repo-{i}.svg", render_repo(repo_data, i, fonts, sample=is_sample)))

    for filename, content in specs:
        targets = (
            [(PREVIEW_DIR / "cards" / filename, content)]
            if STATIC
            else [(CARDS_DIR / filename, content), (PREVIEW_DIR / "cards" / filename, content)]
        )
        for path, svg_text in targets:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(svg_text, encoding="utf-8")
            validate_svg(path, svg_text)

    if not STATIC:
        update_readme_repo_block(pins)

    page = [
        '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Gajanan Raje — FORMA Profile Preview</title>"
        f"<style>body{{background:#E9E3D7;margin:24px;font-family:sans-serif}}.stack{{max-width:900px;margin:auto;display:flex;flex-direction:column;gap:18px}}"
        ".tiles{display:flex;gap:1.25%}.tiles img{width:32.5%}.repos{display:grid;grid-template-columns:1fr 1fr;gap:12px}.repos img{width:100%}"
        "img{max-width:100%;height:auto;display:block}@media(max-width:640px){.repos{grid-template-columns:1fr}.tiles{flex-direction:column}.tiles img{width:100%}}</style>"
        '<main class="stack">'
        '<img src="cards/hero.svg" alt="Hero">'
        '<img src="cards/divider.svg" alt="">'
        '<section class="repos">'
    ]
    page += [f'<img src="cards/repo-{i}.svg" alt="{esc(p["name"])}">' for i, p in enumerate(pins, 1)]
    page += [
        "</section>"
        '<img src="cards/contributions.svg" alt="Contributions">'
        '<img src="cards/monthly.svg" alt="Monthly">'
        '<section class="tiles">'
        '<img src="cards/tile-build.svg" alt="Build">'
        '<img src="cards/tile-data.svg" alt="Data">'
        '<img src="cards/tile-learn.svg" alt="Learn">'
        "</section>"
        '<img src="cards/footer.svg" alt="Footer">'
        "</main>"
    ]
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    (PREVIEW_DIR / "index.html").write_text("".join(page), encoding="utf-8")

    print(f"Validated {len(specs)} SVG cards as XML. sample={is_sample} static={STATIC}")

    if os.getenv("SKIP_BROWSER") != "1":
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as p:
                browser = p.chromium.launch()
                pg = browser.new_page(viewport={"width": 1000, "height": 2400})
                pg.goto((PREVIEW_DIR / "index.html").resolve().as_uri())
                shots = PREVIEW_DIR / "screenshots"
                shots.mkdir(exist_ok=True)
                pg.wait_for_timeout(1200)
                pg.screenshot(path=str(shots / "animated-1s.png"), full_page=True)
                pg.wait_for_timeout(3800)
                pg.screenshot(path=str(shots / "animated-5s.png"), full_page=True)
                rm = browser.new_page(viewport={"width": 1000, "height": 2400}, reduced_motion="reduce")
                rm.goto((PREVIEW_DIR / "index.html").resolve().as_uri())
                rm.wait_for_timeout(400)
                rm.screenshot(path=str(shots / "reduced-motion.png"), full_page=True)
                browser.close()
                print("Captured Playwright preview screenshots.")
        except ImportError:
            if os.getenv("REQUIRE_BROWSER") == "1":
                raise RuntimeError("Playwright missing")


if __name__ == "__main__":
    main()
