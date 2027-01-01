#!/usr/bin/env python3
"""Render AURA — Apple-Inspired Liquid Glass SVG portfolio cards.

Color system:
  Midnight Blue   #090F1E / #111B36
  Ivory           #F4F1EA
  Soft Slate      #B6C2DA
  Electric Blue   #4F8BFF
  Subtle Violet   #9B87F5

Reads real metrics from data/contributions.json and data/repos.json.
Embeds the user's real portrait photo from assets/portrait.jpg as a data URI
(no external hrefs, no generated portrait, GitHub-safe XML).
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
ASSETS_DIR = ROOT / "assets"
PREVIEW_DIR = ROOT / "preview"

# AURA Liquid Glass Palette
MIDNIGHT = "#090F1E"
MIDNIGHT_LIGHT = "#111B36"
IVORY = "#F4F1EA"
SLATE = "#B6C2DA"
MUTED = "#7F8EA9"
BLUE = "#4F8BFF"
VIOLET = "#9B87F5"
EMPTY_CELL = "#18233E"
GLASS_STROKE = "#FFFFFF"

STATIC = os.getenv("STATIC") == "1"


def esc(value):
    return html.escape(str(value), quote=True)


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default


def load_portrait_data_uri():
    for name in ("portrait.jpg", "portrait.jpeg", "portrait.png"):
        p = ASSETS_DIR / name
        if p.exists():
            mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
            return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")
    return None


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
            "@keyframes breathe{0%,100%{opacity:1}50%{opacity:.55}}",
            "@keyframes nudge{0%,80%,100%{transform:translateX(0)}88%{transform:translateX(3px)}94%{transform:translateX(0)}}",
            "@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}",
        ]
    return "".join(rules)


def svg_open(w, h, fonts=None, title=None, decorative=False, font_keys=("serif", "sans", "mono")):
    if decorative:
        a11y = ' aria-hidden="true"'
        title_el = ""
    else:
        a11y = ' role="img" aria-labelledby="svg-title"'
        title_el = f'<title id="svg-title">{esc(title or "AURA profile card")}</title>'
    style_el = f"<style><![CDATA[{style_block(fonts, font_keys)}]]></style>" if (font_keys and fonts) else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"{a11y}>'
        f"{title_el}"
        f"{style_el}"
    )


def glass_defs(prefix="g"):
    return (
        f'<linearGradient id="{prefix}Bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{MIDNIGHT}"/>'
        f'<stop offset="55%" stop-color="{MIDNIGHT_LIGHT}"/>'
        '<stop offset="100%" stop-color="#0C1428"/>'
        '</linearGradient>'
        f'<radialGradient id="{prefix}OrbBlue" cx="18%" cy="18%" r="58%">'
        f'<stop offset="0%" stop-color="{BLUE}" stop-opacity="0.26"/>'
        f'<stop offset="100%" stop-color="{BLUE}" stop-opacity="0"/>'
        '</radialGradient>'
        f'<radialGradient id="{prefix}OrbViolet" cx="84%" cy="82%" r="54%">'
        f'<stop offset="0%" stop-color="{VIOLET}" stop-opacity="0.22"/>'
        f'<stop offset="100%" stop-color="{VIOLET}" stop-opacity="0"/>'
        '</radialGradient>'
        f'<linearGradient id="{prefix}Rim" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{GLASS_STROKE}" stop-opacity="0.34"/>'
        f'<stop offset="50%" stop-color="{BLUE}" stop-opacity="0.16"/>'
        f'<stop offset="100%" stop-color="{VIOLET}" stop-opacity="0.24"/>'
        '</linearGradient>'
        f'<linearGradient id="{prefix}Accent" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="{BLUE}"/>'
        f'<stop offset="100%" stop-color="{VIOLET}"/>'
        '</linearGradient>'
    )


def sample_badge(sample, x=746, y=14):
    if not sample:
        return ""
    return (
        f'<rect x="{x}" y="{y}" width="128" height="22" rx="11" fill="#3B2340" stroke="{VIOLET}" stroke-opacity="0.6"/>'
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
    """High-contrast 14x14 vector logo mark tuned for Midnight Liquid Glass."""
    paths = {
        "python": (
            '<path fill="#5C9CE6" d="M11.9 2C7.8 2 8.1 3.8 8.1 3.8v1.9h4v.6H6.5S3 5.9 3 10.1s3 4 3 4h1.8v-2s-.1-3 3-3h5.1s2.9.1 2.9-2.8V4.8S19.2 2 11.9 2z"/>'
            '<path fill="#F3C84B" d="M12.1 22c4.1 0 3.8-1.8 3.8-1.8v-1.9h-4v-.6h5.6S21 18.1 21 13.9s-3-4-3-4h-1.8v2s.1 3-3 3H8.1s-2.9-.1-2.9 2.8v1.5S4.8 22 12.1 22z"/>'
        ),
        "sql": (
            f'<ellipse cx="12" cy="6" rx="7.5" ry="3" fill="none" stroke="{BLUE}" stroke-width="2"/>'
            f'<path fill="none" stroke="{BLUE}" stroke-width="2" d="M4.5 6v12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3V6"/>'
            f'<path fill="none" stroke="{VIOLET}" stroke-width="2" d="M4.5 12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3"/>'
        ),
        "pandas": (
            '<rect x="5" y="3" width="3" height="6" rx="1" fill="#E6ECFF"/>'
            '<rect x="5" y="10.5" width="3" height="3" rx="0.8" fill="#F3C84B"/>'
            '<rect x="5" y="15" width="3" height="6" rx="1" fill="#E6ECFF"/>'
            '<rect x="10.5" y="2" width="3" height="14" rx="1" fill="#E6ECFF"/>'
            '<rect x="16" y="3" width="3" height="6" rx="1" fill="#E6ECFF"/>'
            f'<rect x="16" y="10.5" width="3" height="3" rx="0.8" fill="{VIOLET}"/>'
            '<rect x="16" y="15" width="3" height="6" rx="1" fill="#E6ECFF"/>'
        ),
        "numpy": (
            '<path fill="#5B8EFF" d="M12 2L3.5 6.8v10.4L12 22l8.5-4.8V6.8L12 2z"/>'
            '<path fill="#7AC8FF" d="M12 10.6L6.8 7.6 12 4.5l5.2 3.1-5.2 3z"/>'
        ),
        "excel": (
            '<rect x="3" y="4" width="18" height="16" rx="2" fill="#2E9D60"/>'
            f'<path fill="none" stroke="{IVORY}" stroke-width="2.2" stroke-linecap="round" d="M7.5 8.5l5 7M12.5 8.5l-5 7"/>'
        ),
        "matplotlib": (
            f'<circle cx="12" cy="12" r="9" fill="#18233E" stroke="{SLATE}" stroke-width="1.6"/>'
            f'<path fill="{VIOLET}" d="M12 12L12 4.5A7.5 7.5 0 0 1 18.8 8.8Z"/>'
            f'<path fill="{BLUE}" d="M12 12L18.8 8.8A7.5 7.5 0 0 1 15.5 18.6Z"/>'
            '<path fill="#7AC8FF" d="M12 12L15.5 18.6A7.5 7.5 0 0 1 5.2 14.5Z"/>'
        ),
        "seaborn": (
            '<path fill="#4F8BFF" fill-opacity="0.38" stroke="#6CA4FF" stroke-width="1.8" d="M3 17c2.5-6 5-9 9-9s6.5 3 9 9Z"/>'
            f'<path fill="none" stroke="{VIOLET}" stroke-width="1.8" d="M3 18c2-3.5 4.5-6 8.5-6s6 2.5 9.5 6"/>'
        ),
        "powerbi": (
            '<rect x="4" y="12.5" width="4.2" height="8.5" rx="1" fill="#C99B24"/>'
            '<rect x="9.9" y="8" width="4.2" height="13" rx="1" fill="#E6BC41"/>'
            '<rect x="15.8" y="3" width="4.2" height="18" rx="1" fill="#F7D86B"/>'
        ),
    }
    body = paths.get(key)
    if not body:
        return ""
    return f'<g transform="translate({x},{y}) scale(0.66)">{body}</g>'


def render_hero(contrib, repos, fonts):
    """AURA Apple-inspired Liquid Glass hero with real embedded portrait photo."""
    year = contrib.get("year", date.today().year)
    recent_total = get_recent_total(contrib)
    pub_repos = int(repos.get("public_repos", 0))
    portrait_uri = load_portrait_data_uri()
    title = (
        f"Gajanan Harinarayan Raje — AURA Portfolio. TYBCA student focused on data analytics, "
        f"business intelligence, and web development ({pub_repos} public repos, {recent_total} contributions in last 12 months)"
    )
    dot_anim = "" if STATIC else ' style="animation:breathe 3.2s ease-in-out infinite"'

    out = [
        svg_open(900, 404, fonts, title=title, font_keys=("serif", "sans", "mono")),
        "<defs>",
        glass_defs("h"),
        f'<linearGradient id="nameGrad" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="{IVORY}"/>'
        f'<stop offset="55%" stop-color="#9CC0FF"/>'
        f'<stop offset="100%" stop-color="{VIOLET}"/>'
        '</linearGradient>',
        # Subtle painted feathered edge vignette gradients blending portrait naturally
        '<clipPath id="portraitClip"><rect x="578" y="34" width="276" height="336" rx="22"/></clipPath>',
        '<linearGradient id="edgeLeft" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="#0B1326" stop-opacity="0.72"/>'
        '<stop offset="32%" stop-color="#0B1326" stop-opacity="0"/>'
        '</linearGradient>',
        '<linearGradient id="edgeBottom" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="52%" stop-color="#0A1020" stop-opacity="0"/>'
        '<stop offset="100%" stop-color="#0A1020" stop-opacity="0.86"/>'
        '</linearGradient>',
        '<linearGradient id="edgeTop" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{BLUE}" stop-opacity="0.22"/>'
        '<stop offset="28%" stop-color="#0A1020" stop-opacity="0"/>'
        '</linearGradient>',
        '<linearGradient id="edgeRight" x1="1" y1="0" x2="0" y2="0">'
        f'<stop offset="0%" stop-color="{VIOLET}" stop-opacity="0.28"/>'
        '<stop offset="24%" stop-color="#0A1020" stop-opacity="0"/>'
        '</linearGradient>',
        '<radialGradient id="edgeCorner" cx="50%" cy="42%" r="62%">'
        '<stop offset="58%" stop-color="#0A1020" stop-opacity="0"/>'
        '<stop offset="100%" stop-color="#0A1020" stop-opacity="0.58"/>'
        '</radialGradient>',
        "</defs>",
        # Midnight base + soft blue/violet ambient light orbs
        '<rect x="0" y="0" width="900" height="404" rx="20" fill="url(#hBg)"/>',
        '<rect x="0" y="0" width="900" height="404" rx="20" fill="url(#hOrbBlue)"/>',
        '<rect x="0" y="0" width="900" height="404" rx="20" fill="url(#hOrbViolet)"/>',
        # Outer liquid glass specular rim
        '<rect x="1" y="1" width="898" height="402" rx="19" fill="none" stroke="url(#hRim)" stroke-width="1.3"/>',
        # Subtle top glass highlight streak
        f'<rect x="28" y="1" width="320" height="1.5" rx="1" fill="{GLASS_STROKE}" fill-opacity="0.32"/>',
        # Left column: frosted eyebrow capsule
        f'<rect x="44" y="42" width="218" height="28" rx="14" fill="{GLASS_STROKE}" fill-opacity="0.07" stroke="{GLASS_STROKE}" stroke-opacity="0.16" stroke-width="1"/>',
        f'<circle cx="60" cy="56" r="3.5" fill="{BLUE}"{dot_anim}/>',
        f'<text x="72" y="60" class="m" font-size="10" fill="{SLATE}" letter-spacing="1.2">AURA · PORTFOLIO · {year}</text>',
        # Name typography
        f'<text x="44" y="138" class="s" font-size="56" fill="{IVORY}">Gajanan</text>',
        '<text x="44" y="189" class="s" font-size="37" fill="url(#nameGrad)">Harinarayan Raje</text>',
        # Electric blue → violet accent rule
        '<rect x="46" y="208" width="82" height="3" rx="1.5" fill="url(#hAccent)"/>',
        # Introduction
        f'<text x="46" y="245" class="b" font-size="15.5" fill="{IVORY}" fill-opacity="0.95">TYBCA student working with data, dashboards, and Python.</text>',
        f'<text x="46" y="270" class="b" font-size="13.8" fill="{SLATE}">Turning raw datasets into clear, honest insights and</text>',
        f'<text x="46" y="290" class="b" font-size="13.8" fill="{SLATE}">practical tools — built carefully and documented publicly.</text>',
        # Frosted Liquid Glass metadata capsule
        f'<rect x="44" y="316" width="496" height="54" rx="14" fill="{GLASS_STROKE}" fill-opacity="0.065" stroke="url(#hRim)" stroke-width="1.1"/>',
        f'<text x="64" y="338" class="m" font-size="9" fill="{MUTED}" letter-spacing="0.9">EDUCATION &amp; LOCATION</text>',
        f'<text x="64" y="356" class="b" font-size="11.5" fill="{IVORY}">MGM&#x27;s College of CS &amp; IT, Nanded · SRTMUN · 2027</text>',
        f'<line x1="422" y1="329" x2="422" y2="357" stroke="{GLASS_STROKE}" stroke-opacity="0.16" stroke-width="1"/>',
        f'<text x="440" y="338" class="m" font-size="9" fill="{MUTED}" letter-spacing="0.9">PUBLIC REPOS</text>',
        f'<text x="440" y="358" class="s" font-size="15.5" fill="{BLUE}">{pub_repos}</text>',
        # Right column: ambient glow halo behind portrait
        f'<rect x="570" y="26" width="292" height="352" rx="26" fill="{BLUE}" fill-opacity="0.09"/>',
        f'<rect x="574" y="30" width="284" height="344" rx="24" fill="none" stroke="url(#hAccent)" stroke-opacity="0.32" stroke-width="1.2"/>',
    ]

    # Real uploaded portrait photo blended artistically with feathered/painted edges
    if portrait_uri:
        out += [
            '<g clip-path="url(#portraitClip)">',
            f'<image x="578" y="34" width="276" height="336" preserveAspectRatio="xMidYMin slice" href="{portrait_uri}"/>',
            # Soft painted/feathered edge blend into the Midnight Blue glass hero
            '<rect x="578" y="34" width="276" height="336" fill="url(#edgeLeft)"/>',
            '<rect x="578" y="34" width="276" height="336" fill="url(#edgeRight)"/>',
            '<rect x="578" y="34" width="276" height="336" fill="url(#edgeTop)"/>',
            '<rect x="578" y="34" width="276" height="336" fill="url(#edgeBottom)"/>',
            '<rect x="578" y="34" width="276" height="336" fill="url(#edgeCorner)"/>',
            # Frosted bottom nameplate pill (clear of face & collar)
            f'<rect x="598" y="320" width="236" height="34" rx="17" fill="#0B1326" fill-opacity="0.62" stroke="{GLASS_STROKE}" stroke-opacity="0.22" stroke-width="1"/>',
            f'<text x="716" y="341" text-anchor="middle" class="m" font-size="10" fill="{IVORY}" letter-spacing="0.6">Gajanan Raje · Nanded, IN</text>',
            '</g>',
        ]
    else:
        out += [
            f'<rect x="578" y="34" width="276" height="336" rx="22" fill="{GLASS_STROKE}" fill-opacity="0.06"/>',
            f'<text x="716" y="206" text-anchor="middle" class="m" font-size="11" fill="{SLATE}">assets/portrait.jpg missing</text>',
        ]

    # Specular glass bezel frame around portrait
    out += [
        '<rect x="578" y="34" width="276" height="336" rx="22" fill="none" stroke="url(#hRim)" stroke-width="1.4"/>',
        sample_badge(contrib.get("sample"), x=728, y=10),
        "</svg>",
    ]
    return "".join(out)


def render_contributions(contrib, fonts):
    """Rolling 52-week heatmap in AURA Midnight → Electric Blue → Violet scale."""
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
        f'<defs>{glass_defs("c")}</defs>',
        '<rect x="0" y="0" width="900" height="268" rx="18" fill="url(#cBg)"/>',
        '<rect x="0" y="0" width="900" height="268" rx="18" fill="url(#cOrbBlue)"/>',
        '<rect x="1" y="1" width="898" height="266" rx="17" fill="none" stroke="url(#cRim)" stroke-width="1.2"/>',
        f'<text x="34" y="42" class="s" font-size="25" fill="{IVORY}">Contribution rhythm</text>',
        f'<text x="34" y="61" class="m" font-size="10" fill="{MUTED}">'
        + (f"ROLLING 12 MONTHS · {year} YTD: {year_total:,}" if is_rolling else f"CALENDAR YEAR {year}")
        + "</text>",
        f'<text x="866" y="43" text-anchor="end" class="s" font-size="24" fill="{BLUE}">{recent_total:,}</text>',
        f'<text x="866" y="60" text-anchor="end" class="m" font-size="10" fill="{MUTED}">'
        + ("contributions (last 12 mo)" if is_rolling else "contributions this year")
        + "</text>",
        f'<line x1="34" y1="74" x2="866" y2="74" stroke="{GLASS_STROKE}" stroke-opacity="0.12" stroke-width="1"/>',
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
                color = "#264887"
            elif count <= 5:
                color = BLUE
            elif count <= 15:
                color = "#7486FF"
            else:
                color = VIOLET
            out.append(f'<rect x="{cx}" y="{cy}" width="{cell_size}" height="{cell_size}" rx="3" fill="{color}"/>')

        range_label = f"{parsed[0][0].strftime('%b %d, %Y')}  →  {parsed[-1][0].strftime('%b %d, %Y')}"
        out.append(f'<text x="64" y="238" class="m" font-size="10" fill="{MUTED}">{esc(range_label)}</text>')
        lx = 708
        out.append(f'<text x="{lx - 10}" y="238" text-anchor="end" class="m" font-size="10" fill="{MUTED}">Less</text>')
        for i, swatch in enumerate([EMPTY_CELL, "#264887", BLUE, "#7486FF", VIOLET]):
            out.append(f'<rect x="{lx + i * 16}" y="227" width="12" height="12" rx="3" fill="{swatch}"/>')
        out.append(f'<text x="{lx + 5 * 16 + 4}" y="238" class="m" font-size="10" fill="{MUTED}">More</text>')
    else:
        out.append(
            f'<text x="450" y="168" text-anchor="middle" class="m" font-size="13" fill="{SLATE}">'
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
        f'<defs>{glass_defs("m")}'
        f'<linearGradient id="peakBar" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{VIOLET}"/>'
        f'<stop offset="100%" stop-color="{BLUE}"/>'
        '</linearGradient></defs>',
        '<rect x="0" y="0" width="900" height="336" rx="18" fill="url(#mBg)"/>',
        '<rect x="0" y="0" width="900" height="336" rx="18" fill="url(#mOrbViolet)"/>',
        '<rect x="1" y="1" width="898" height="334" rx="17" fill="none" stroke="url(#mRim)" stroke-width="1.2"/>',
        f'<text x="34" y="42" class="s" font-size="25" fill="{IVORY}">Monthly activity</text>',
        f'<text x="34" y="61" class="m" font-size="10" fill="{MUTED}">LAST 12 MONTHS · VERIFIED GITHUB EVENTS</text>',
        f'<line x1="34" y1="74" x2="866" y2="74" stroke="{GLASS_STROKE}" stroke-opacity="0.12" stroke-width="1"/>',
    ]

    base_y = 264
    max_h = 150
    for frac in (0.25, 0.5, 0.75, 1.0):
        gy = base_y - max_h * frac
        out.append(
            f'<line x1="40" y1="{gy:.1f}" x2="678" y2="{gy:.1f}" stroke="{GLASS_STROKE}" stroke-opacity="0.08" stroke-width="1" stroke-dasharray="3,4"/>'
        )
    out.append(f'<line x1="40" y1="{base_y}" x2="678" y2="{base_y}" stroke="{GLASS_STROKE}" stroke-opacity="0.22" stroke-width="1.2"/>')

    for i, m in enumerate(months):
        v = int(m.get("count", 0))
        x = 50 + i * 52
        h = max(3, max_h * v / mx) if v > 0 else 3
        y = base_y - h
        fill = "url(#peakBar)" if (i == best_idx and best > 0) else ("#4B6BA8" if v > 0 else EMPTY_CELL)
        out.append(
            f'<rect x="{x}" y="{y:.1f}" width="32" height="{h:.1f}" rx="5" fill="{fill}"/>'
            f'<text x="{x + 16}" y="284" text-anchor="middle" class="m" font-size="10" fill="{MUTED}">{esc(str(m.get("month", ""))[-3:])}</text>'
        )
        if v > 0:
            label_color = VIOLET if i == best_idx else SLATE
            label_size = 12.5 if i == best_idx else 10
            out.append(
                f'<text x="{x + 16}" y="{max(92, y - 7):.1f}" text-anchor="middle" class="m" font-size="{label_size}" fill="{label_color}">{v}</text>'
            )

    out.append(f'<line x1="706" y1="90" x2="706" y2="304" stroke="{GLASS_STROKE}" stroke-opacity="0.12" stroke-width="1"/>')

    metrics = [
        ("12-MO TOTAL", total_12m, "events", BLUE),
        ("ACTIVE DAYS", int(contrib.get("active_days", 0)), "days", IVORY),
        ("LONGEST STREAK", int(contrib.get("longest_streak", 0)), "days", IVORY),
        ("CURRENT STREAK", int(contrib.get("current_streak", 0)), "days", VIOLET if contrib.get("current_streak", 0) else SLATE),
    ]
    for i, (label, val, unit, color) in enumerate(metrics):
        my = 108 + i * 47
        out += [
            f'<text x="728" y="{my}" class="m" font-size="9.5" fill="{MUTED}">{label}</text>',
            f'<text x="728" y="{my + 23}" class="s" font-size="22" fill="{color}">{val:,}</text>',
            f'<text x="794" y="{my + 22}" class="m" font-size="10.5" fill="{MUTED}">{unit}</text>',
        ]

    out += [
        f'<line x1="728" y1="284" x2="862" y2="284" stroke="{GLASS_STROKE}" stroke-opacity="0.12" stroke-width="1"/>',
        f'<circle cx="732" cy="298" r="3" fill="{VIOLET}"/>',
        f'<text x="742" y="301" class="m" font-size="9.5" fill="{MUTED}">BUSIEST DAY</text>',
        f'<text x="728" y="318" class="m" font-size="11.5" fill="{IVORY}">{esc(b_date)} · {b_count}</text>',
        sample_badge(contrib.get("sample")),
        "</svg>",
    ]
    return "".join(out)


def render_tile(kind, value, subtitle, fonts, sample=False):
    colors = {"BUILD": BLUE, "DATA": VIOLET, "LEARN": "#7AC8FF"}
    color = colors[kind]
    cta = {"BUILD": "VIEW REPOS", "DATA": "ACTIVITY LOG", "LEARN": "EXPLORE WORK"}[kind]
    v = max(0, int(value))
    title = f"{kind}: {v:,} {subtitle.lower()}"

    return "".join([
        svg_open(300, 214, fonts, title=title, font_keys=("serif", "mono")),
        f'<defs>{glass_defs("t" + kind)}</defs>',
        f'<rect x="0" y="0" width="300" height="214" rx="18" fill="url(#t{kind}Bg)"/>',
        f'<rect x="0" y="0" width="300" height="214" rx="18" fill="url(#t{kind}OrbBlue)"/>',
        f'<rect x="1" y="1" width="298" height="212" rx="17" fill="{GLASS_STROKE}" fill-opacity="0.045" stroke="url(#t{kind}Rim)" stroke-width="1.2"/>',
        f'<rect x="24" y="1" width="68" height="2.5" rx="1" fill="{color}"/>',
        f'<text x="24" y="42" class="m" font-size="11" fill="{color}" letter-spacing="1.2">{kind}</text>',
        f'<text x="24" y="65" class="m" font-size="9.5" fill="{MUTED}">{esc(subtitle)}</text>',
        f'<text x="24" y="133" class="s" font-size="48" fill="{IVORY}">{v:,}</text>',
        f'<line x1="24" y1="160" x2="276" y2="160" stroke="{GLASS_STROKE}" stroke-opacity="0.12" stroke-width="1"/>',
        f'<text x="24" y="188" class="m" font-size="10.5" fill="{SLATE}">{cta}</text>',
        f'<path d="M256 184h15m-4 -4l4 4 -4 4" stroke="{color}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" fill="none"'
        + ("" if STATIC else ' style="animation:nudge 4s infinite"')
        + "/>",
        sample_badge(sample, x=156, y=14),
        "</svg>",
    ])


def render_repo(repo_data, index, fonts, sample=False):
    accent = BLUE if index % 2 == 1 else VIOLET
    name = repo_data.get("name", "Repository")
    desc = repo_data.get("description") or "No description provided on GitHub."
    lang = repo_data.get("language") or "Not specified"
    lang_color = repo_data.get("language_color") or BLUE
    stars = int(repo_data.get("stars", 0))
    techs = detect_repo_techs(repo_data)
    title = f"Project {index:02d}: {name} — {lang}, {stars} stars"

    title_lines = wrap_repo_name(name, max_chars=27, max_lines=2)
    desc_lines = wrap_text(desc, max_chars=52, max_lines=3)
    p = f"r{index}"

    out = [
        svg_open(440, 230, fonts, title=title, font_keys=("serif", "sans", "mono")),
        f'<defs>{glass_defs(p)}</defs>',
        f'<rect x="0" y="0" width="440" height="230" rx="16" fill="url(#{p}Bg)"/>',
        f'<rect x="0" y="0" width="440" height="230" rx="16" fill="url(#{p}Orb{"Blue" if index % 2 == 1 else "Violet"})"/>',
        f'<rect x="1" y="1" width="438" height="228" rx="15" fill="{GLASS_STROKE}" fill-opacity="0.045" stroke="url(#{p}Rim)" stroke-width="1.2"/>',
        f'<rect x="24" y="1" width="60" height="2.5" rx="1" fill="{accent}"/>',
        f'<text x="24" y="30" class="m" font-size="10" fill="{accent}" letter-spacing="1.0">PROJECT {index:02d}</text>',
        f'<circle cx="308" cy="26" r="3.5" fill="{esc(lang_color)}"/>',
        f'<text x="318" y="30" class="m" font-size="9.5" fill="{SLATE}">{esc(lang[:18])}</text>',
        f'<line x1="24" y1="42" x2="416" y2="42" stroke="{GLASS_STROKE}" stroke-opacity="0.1" stroke-width="1"/>',
    ]

    for j, line in enumerate(title_lines):
        out.append(f'<text x="24" y="{70 + j * 23}" class="s" font-size="18.5" fill="{IVORY}">{esc(line)}</text>')

    desc_start_y = 70 + len(title_lines) * 23 + 8
    for j, line in enumerate(desc_lines):
        out.append(f'<text x="24" y="{desc_start_y + j * 17}" class="b" font-size="11.8" fill="{SLATE}">{esc(line)}</text>')

    out.append(f'<line x1="24" y1="181" x2="416" y2="181" stroke="{GLASS_STROKE}" stroke-opacity="0.1" stroke-width="1"/>')

    ix = 24
    for tech in techs:
        out.append(mini_tech_icon(tech, ix, 194))
        ix += 23

    if not techs:
        out.append(f'<text x="24" y="206" class="m" font-size="10" fill="{MUTED}">{esc(lang)}</text>')

    out += [
        f'<text x="382" y="206" text-anchor="end" class="m" font-size="10.5" fill="{SLATE}">★ {stars}</text>',
        f'<path d="M398 202h14m-4 -4l4 4 -4 4" stroke="{accent}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>',
        sample_badge(sample, x=290, y=10),
        "</svg>",
    ]
    return "".join(out)


def render_divider():
    """Purely decorative AURA hairline divider — zero embedded fonts (< 600 B)."""
    return "".join([
        svg_open(900, 22, fonts=None, decorative=True, font_keys=()),
        '<defs><linearGradient id="divLine" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="{BLUE}" stop-opacity="0"/>'
        f'<stop offset="30%" stop-color="{BLUE}" stop-opacity="0.5"/>'
        f'<stop offset="50%" stop-color="{VIOLET}" stop-opacity="0.8"/>'
        f'<stop offset="70%" stop-color="{BLUE}" stop-opacity="0.5"/>'
        f'<stop offset="100%" stop-color="{VIOLET}" stop-opacity="0"/>'
        '</linearGradient></defs>',
        '<line x1="16" y1="11" x2="884" y2="11" stroke="url(#divLine)" stroke-width="1.2"/>',
        f'<circle cx="450" cy="11" r="3" fill="{IVORY}" fill-opacity="0.85"/>',
        "</svg>",
    ])


def render_footer(contrib, fonts):
    year = contrib.get("year", date.today().year)
    title = f"Gajanan Harinarayan Raje — AURA Liquid Glass Portfolio, Nanded, Maharashtra, India ({year})"
    return "".join([
        svg_open(900, 118, fonts, title=title, font_keys=("serif", "mono")),
        f'<defs>{glass_defs("f")}</defs>',
        '<rect x="0" y="0" width="900" height="118" rx="18" fill="url(#fBg)"/>',
        '<rect x="0" y="0" width="900" height="118" rx="18" fill="url(#fOrbBlue)"/>',
        '<rect x="0" y="0" width="900" height="118" rx="18" fill="url(#fOrbViolet)"/>',
        '<rect x="1" y="1" width="898" height="116" rx="17" fill="none" stroke="url(#fRim)" stroke-width="1.2"/>',
        '<rect x="28" y="114" width="844" height="2.5" rx="1" fill="url(#fAccent)"/>',
        f'<text x="40" y="52" class="s" font-size="24" fill="{IVORY}">Gajanan Raje</text>',
        f'<text x="40" y="76" class="m" font-size="10.5" fill="{SLATE}">AURA · Crafted data, calm clarity</text>',
        f'<text x="860" y="50" text-anchor="end" class="m" font-size="10.5" fill="{VIOLET}">NANDED, MAHARASHTRA, INDIA</text>',
        f'<text x="860" y="76" text-anchor="end" class="m" font-size="10" fill="{MUTED}">Liquid Glass portfolio · © {year}</text>',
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
        "<title>Gajanan Raje — AURA Portfolio Preview</title>"
        "<style>body{background:#060A14;margin:24px;font-family:sans-serif}.stack{max-width:900px;margin:auto;display:flex;flex-direction:column;gap:18px}"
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
                # Desktop animated
                pg = browser.new_page(viewport={"width": 1000, "height": 2400})
                pg.goto((PREVIEW_DIR / "index.html").resolve().as_uri())
                shots = PREVIEW_DIR / "screenshots"
                shots.mkdir(exist_ok=True)
                pg.wait_for_timeout(1200)
                pg.screenshot(path=str(shots / "animated-1s.png"), full_page=True)
                pg.wait_for_timeout(3800)
                pg.screenshot(path=str(shots / "animated-5s.png"), full_page=True)
                # Desktop reduced motion
                rm = browser.new_page(viewport={"width": 1000, "height": 2400}, reduced_motion="reduce")
                rm.goto((PREVIEW_DIR / "index.html").resolve().as_uri())
                rm.wait_for_timeout(400)
                rm.screenshot(path=str(shots / "reduced-motion.png"), full_page=True)
                # Mobile layout preview
                mob = browser.new_page(viewport={"width": 390, "height": 1200})
                mob.goto((PREVIEW_DIR / "index.html").resolve().as_uri())
                mob.wait_for_timeout(500)
                mob.screenshot(path=str(shots / "mobile.png"), full_page=True)
                browser.close()
                print("Captured desktop, reduced-motion, and mobile Playwright preview screenshots.")
        except ImportError:
            if os.getenv("REQUIRE_BROWSER") == "1":
                raise RuntimeError("Playwright missing")


if __name__ == "__main__":
    main()
