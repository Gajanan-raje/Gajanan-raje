#!/usr/bin/env python3
"""Render AURA v3.1 — Interactive, 3D-Layered, Expanded Data Analyst GitHub Profile SVG Suite.

Palette: Warm Alabaster (#F7F5F0) / Graphite Ink (#1C2120) / Deep Spruce Teal (#0F5C5C) / Warm Ochre (#C27A2C)
Consumes design-tokens.json as single source of truth.
GitHub-safe SVG only: zero <script>, zero external href, accessible <title>, STATIC=1 fallback.
"""
import base64
import html
import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
CARDS_DIR = ROOT / "cards"
ART_DIR = ROOT / "assets" / "art_v3"
PREVIEW_DIR = ROOT / "preview"

# Load locked AURA v3 design tokens
TOKENS = json.loads((ROOT / "design-tokens.json").read_text(encoding="utf-8"))
C60 = TOKENS["color"]["rule_60_base"]
C30 = TOKENS["color"]["rule_30_ink_structure"]
C10 = TOKENS["color"]["rule_10_accent"]
HEAT = TOKENS["color"]["heatmap_scale"]
TYPO = TOKENS["typography"]
RAD = TOKENS["radius_px"]

CANVAS = C60["bg_canvas"]        # #F7F5F0
SURFACE = C60["bg_surface"]      # #FFFFFF
SUBTLE = C60["bg_subtle"]        # #EFECE5
INK = C30["ink_primary"]         # #1C2120
MUTED = C30["ink_secondary"]     # #4A5452
DIM = C30["ink_tertiary"]        # #6E7875
RULE = C30["border_rule"]        # #DDD9CF
STRONG = C30["border_strong"]    # #C5BFB2
TEAL = C10["accent_primary"]     # #0F5C5C
TEAL_MID = C10["accent_mid"]     # #1E7E7C
TEAL_LT = C10["accent_light"]    # #5CA3A0
TEAL_SF = C10["accent_soft"]     # #DCE9E7
OCHRE = C10["accent_highlight"]  # #C27A2C
OCHRE_SF = C10["accent_highlight_soft"]

STATIC = os.getenv("STATIC") == "1"

PROJECT_ART = {
    1: ("proj_1_agriculture.jpg", False),
    2: ("proj_2_supermarket.jpg", False),
    3: ("proj_3_eda.jpg", False),
    4: ("proj_4_numpy_pandas.jpg", True),
    5: ("proj_5_sql_excel.jpg", True),
    6: ("proj_6_python.jpg", True),
}

FOCUS_AREAS = [
    ("1", "DATA ANALYTICS", "PRIMARY", "Cleaning, EDA, SQL, Excel & Power BI insights.", TEAL, "chart", "https://github.com/Gajanan-raje/Seasonal-Agriculture-Performance-Analysis"),
    ("2", "AI ENGINEERING", "SECONDARY", "Learning practical Applied AI & model workflows.", TEAL_MID, "nodes", "#learning--current-interests"),
    ("3", "AGENTFORGE OS", "FUTURE FOCUS", "Exploring structured multi-agent workflow ideas.", OCHRE, "layers", "#project-categories--future-exploration"),
    ("4", "WEBSITES & SAAS", "EXPLORING", "Clean analytical web tools and simple interfaces.", INK, "window", "#project-categories--future-exploration"),
    ("5", "AI AUTOMATION", "EXPLORING", "Automating repetitive data & reporting tasks.", TEAL, "flow", "#project-categories--future-exploration"),
    ("6", "VIBE CODING & GAMES", "FUTURE FOCUS", "Rapid creative prototyping with AI assistants.", OCHRE, "grid", "#project-categories--future-exploration"),
    ("7", "YOUTUBE & CONTENT", "FUTURE FOCUS", "Planned educational analytics content automation.", TEAL_MID, "play", "#project-categories--future-exploration"),
    ("8", "APPS & PRODUCTS", "EXPLORING", "Small experimental tools built in public.", INK, "cube", "https://github.com/Gajanan-raje?tab=repositories"),
]


def esc(v):
    return html.escape(str(v), quote=True)


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default


def load_art_uri(filename):
    p = ART_DIR / filename
    if not p.exists():
        return ""
    return "data:image/jpeg;base64," + base64.b64encode(p.read_bytes()).decode()


def wrap_text(text, max_chars, max_lines=3):
    text = " ".join(str(text or "").split())
    if not text:
        return []
    words = text.split(" ")
    lines, cur = [], ""
    for w in words:
        if not cur:
            cur = w
        elif len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
            if len(lines) == max_lines - 1:
                break
    consumed = sum(len(l.split(" ")) for l in lines)
    if cur:
        if len(lines) == max_lines - 1 and consumed + 1 < len(words):
            tail = " ".join(words[consumed:])
            cur = tail[: max(0, max_chars - 1)].rstrip() + "…" if len(tail) > max_chars else tail
        lines.append(cur)
    return [(l[: max(0, max_chars - 1)].rstrip() + "…") if len(l) > max_chars else l for l in lines[:max_lines]]


def wrap_repo_name(name, max_chars=23, max_lines=3):
    parts = [p for p in re.split(r"([-_])", str(name or "")) if p]
    lines, cur = [], ""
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
    elif len(lines) == max_lines and cur and len(lines[-1]) >= max_chars:
        lines[-1] = lines[-1][: max_chars - 1] + "…"
    return [l[: max(0, max_chars - 1)] + "…" if len(l) > max_chars else l for l in lines]


def load_fonts():
    out = {}
    for key in ("serif", "sans", "mono"):
        existing = CARDS_DIR / f"{key}.woff"
        if not existing.exists():
            raise RuntimeError(f"Missing prebuilt font {existing}")
        out[key] = "data:font/woff;base64," + base64.b64encode(existing.read_bytes()).decode()
    return out


def style_block(fonts, font_keys=("serif", "sans", "mono")):
    mapping = {
        "serif": ("S", TYPO["display_stack"], ".d"),
        "sans": ("B", TYPO["body_stack"], ".b"),
        "mono": ("M", TYPO["mono_stack"], ".m"),
    }
    rules = []
    for k in font_keys:
        short, stack, cls = mapping[k]
        rules.append(f"@font-face{{font-family:{short};src:url('{fonts[k]}')}}")
        rules.append(f"{cls}{{font-family:{stack}}}")
    if not STATIC:
        rules += [
            "@keyframes pulse{0%,100%{opacity:1}50%{opacity:.55}}",
            "@keyframes float{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}",
            "@keyframes dash{from{stroke-dashoffset:20}to{stroke-dashoffset:0}}",
            "@keyframes nudge{0%,82%,100%{transform:translateX(0)}90%{transform:translateX(3px)}}",
            "@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}",
        ]
    return "".join(rules)


def svg_open(w, h, fonts=None, title=None, decorative=False, font_keys=("serif", "sans", "mono")):
    if decorative:
        a11y, t_el = ' aria-hidden="true"', ""
    else:
        a11y = ' role="img" aria-labelledby="svg-title"'
        t_el = f'<title id="svg-title">{esc(title or "Portfolio visual")}</title>'
    st = f"<style><![CDATA[{style_block(fonts, font_keys)}]]></style>" if (fonts and font_keys) else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"{a11y}>{t_el}{st}'


def card_3d_frame(w, h, accent=TEAL, r=8, fill=SURFACE):
    """Clean editorial card frame with hairline border and top accent bar (no floating shadow)."""
    return (
        f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="{r}" fill="{fill}" stroke="{RULE}" stroke-width="1"/>'
        f'<rect x="0.5" y="0.5" width="{w-1}" height="3" rx="1.5" fill="{accent}"/>'
    )


def heat_color(count):
    if count == 0:
        return HEAT[0]
    if count <= 2:
        return HEAT[1]
    if count <= 5:
        return HEAT[2]
    if count <= 15:
        return HEAT[3]
    return HEAT[4]


def sample_badge(sample, x=756, y=16):
    if not sample:
        return ""
    return (
        f'<rect x="{x}" y="{y}" width="120" height="22" rx="4" fill="{OCHRE}"/>'
        f'<text x="{x+60}" y="{y+15}" text-anchor="middle" class="m" font-size="9.5" fill="#FFFFFF">SAMPLE DATA</text>'
    )


ICONS = {
    "python": '<path fill="#3776AB" d="M13.9 2C9.2 2 9.5 4.1 9.5 4.1v2.2h4.6v.7H7.7S3.7 6.5 3.7 11.3s3.4 4.6 3.4 4.6h2.1v-2.3s-.1-3.4 3.4-3.4h5.9s3.3.1 3.3-3.2V5.2S22.3 2 13.9 2z"/><circle cx="11.4" cy="4.8" r="0.9" fill="#FFF"/><path fill="#FFD43B" d="M14.1 25c4.7 0 4.4-2.1 4.4-2.1v-2.2h-4.6v-.7h6.4S24.3 20.5 24.3 15.7s-3.4-4.6-3.4-4.6h-2.1v2.3s.1 3.4-3.4 3.4H9.5s-3.3-.1-3.3 3.2v1.8S5.7 25 14.1 25z"/><circle cx="16.6" cy="22.1" r="0.9" fill="#1C2120"/>',
    "sql": '<ellipse cx="14" cy="7" rx="9" ry="3.4" fill="#E6F2F4" stroke="#00618A" stroke-width="2"/><path fill="none" stroke="#00618A" stroke-width="2" d="M5 7v14c0 1.9 4 3.4 9 3.4s9-1.5 9-3.4V7"/><path fill="none" stroke="#E48E00" stroke-width="1.8" d="M5 14c0 1.9 4 3.4 9 3.4s9-1.5 9-3.4"/>',
    "pandas": '<rect x="5" y="3" width="3.8" height="7.5" rx="1" fill="#150458"/><rect x="5" y="12.2" width="3.8" height="3.6" rx="0.8" fill="#FFCA00"/><rect x="5" y="17.5" width="3.8" height="7.5" rx="1" fill="#150458"/><rect x="12" y="2" width="3.8" height="17" rx="1" fill="#150458"/><rect x="19" y="3" width="3.8" height="7.5" rx="1" fill="#150458"/><rect x="19" y="12.2" width="3.8" height="3.6" rx="0.8" fill="#E70488"/><rect x="19" y="17.5" width="3.8" height="7.5" rx="1" fill="#150458"/>',
    "numpy": '<path fill="#4D77CF" d="M14 2L3.5 7.9v12.2L14 26l10.5-5.9V7.9L14 2z"/><path fill="#4DABCF" d="M14 13.4L7.5 9.6 14 5.9l6.5 3.7-6.5 3.8z"/><path fill="#FFFFFF" fill-opacity="0.3" d="M14 13.4v10.1l8-4.5V9.6l-8 3.8z"/>',
    "excel": '<rect x="3" y="4" width="22" height="20" rx="2.5" fill="#217346"/><rect x="14" y="4" width="11" height="20" rx="2.5" fill="#185C37"/><path fill="none" stroke="#FFF" stroke-width="2.4" stroke-linecap="round" d="M7.2 9.5l5.6 9M12.8 9.5l-5.6 9"/>',
    "powerbi": '<rect x="3.5" y="14" width="5.6" height="10.5" rx="1.2" fill="#C99911"/><rect x="11.2" y="9" width="5.6" height="15.5" rx="1.2" fill="#E8B923"/><rect x="18.9" y="3" width="5.6" height="21.5" rx="1.2" fill="#F2C811"/>',
    "matplotlib": '<circle cx="14" cy="14" r="10.6" fill="#FFFFFF" stroke="#11557C" stroke-width="1.8"/><path fill="#11557C" d="M14 14V4.2A9.8 9.8 0 0 1 23 10Z"/><path fill="#0F8B8D" d="M14 14l9-4A9.8 9.8 0 0 1 18.2 22.8Z"/><path fill="#C27A2C" d="M14 14l4.2 8.8A9.8 9.8 0 0 1 5.2 17.8Z"/>',
    "seaborn": '<path fill="#4C72B0" fill-opacity="0.28" stroke="#4C72B0" stroke-width="2" d="M2 20.5c3-8.5 6.2-12.5 12-12.5s9 4 12 12.5Z"/><path fill="none" stroke="#0F5C5C" stroke-width="2" d="M2 22.5c3-5.2 6.2-8.2 12-8.2s9 3 12 8.2"/>',
    "jupyter": '<ellipse cx="14" cy="14" rx="11" ry="6.2" fill="none" stroke="#F37626" stroke-width="2.2"/><circle cx="14" cy="14" r="3.4" fill="#F37626"/><circle cx="5.5" cy="7.5" r="2" fill="#6E6E6E"/><circle cx="22.5" cy="20.5" r="1.7" fill="#9E9E9E"/>',
    "git": '<path fill="#F05032" d="M25.2 12.9L15.1 2.8a1.7 1.7 0 0 0-2.4 0l-3.7 3.7 2.8 2.8a2 2 0 0 1 2.4 2.4l2.7 2.7a2 2 0 1 1-1.2 1.2L13 13v6.8a2 2 0 1 1-1.6 0v-6.9a2 2 0 0 1-1.1-2.6L7.5 7.5 2.6 12.4a1.7 1.7 0 0 0 0 2.4l10.1 10.1a1.7 1.7 0 0 0 2.4 0l10.1-10.1a1.7 1.7 0 0 0 0-2.4z"/>',
    "github": '<path fill="#181717" d="M14 2a12 12 0 0 0-3.8 23.4c.6.1.8-.3.8-.6v-2.2c-3.3.7-4-1.4-4-1.4-.6-1.4-1.3-1.8-1.3-1.8-1.1-.7.1-.7.1-.7 1.2.1 1.8 1.2 1.8 1.2 1.1 1.8 2.8 1.3 3.5 1 .1-.8.4-1.3.8-1.6-2.7-.3-5.5-1.3-5.5-6 0-1.3.5-2.4 1.2-3.2-.1-.3-.5-1.5.1-3.2 0 0 1-.3 3.3 1.2a11.5 11.5 0 0 1 6 0c2.3-1.5 3.3-1.2 3.3-1.2.7 1.7.2 2.9.1 3.2.8.8 1.2 1.9 1.2 3.2 0 4.6-2.8 5.6-5.5 5.9.4.4.8 1.1.8 2.2v3.3c0 .3.2.7.8.6A12 12 0 0 0 14 2z"/>',
}


def focus_icon(kind, color, x=20, y=18):
    if kind == "chart":
        return f'<g transform="translate({x},{y})"><rect x="0" y="14" width="6" height="10" rx="1" fill="{color}" fill-opacity="0.5"/><rect x="9" y="8" width="6" height="16" rx="1" fill="{color}" fill-opacity="0.8"/><rect x="18" y="2" width="6" height="22" rx="1" fill="{color}"/></g>'
    if kind == "nodes":
        return f'<g transform="translate({x},{y})"><line x1="4" y1="20" x2="12" y2="4" stroke="{color}" stroke-width="1.8"/><line x1="12" y1="4" x2="22" y2="18" stroke="{color}" stroke-width="1.8"/><line x1="4" y1="20" x2="22" y2="18" stroke="{color}" stroke-opacity="0.4" stroke-width="1.5"/><circle cx="12" cy="4" r="3.6" fill="{color}"/><circle cx="4" cy="20" r="3.2" fill="{OCHRE}"/><circle cx="22" cy="18" r="3.2" fill="{color}"/></g>'
    if kind == "layers":
        return f'<g transform="translate({x},{y})"><polygon points="12,1 24,7 12,13 0,7" fill="{color}" fill-opacity="0.9"/><polygon points="12,9 24,15 12,21 0,15" fill="{color}" fill-opacity="0.5"/><polygon points="12,15 24,21 12,26 0,21" fill="{color}" fill-opacity="0.25"/></g>'
    if kind == "window":
        return f'<g transform="translate({x},{y})"><rect x="0" y="2" width="24" height="20" rx="3" fill="none" stroke="{color}" stroke-width="2"/><line x1="0" y1="8" x2="24" y2="8" stroke="{color}" stroke-width="1.6"/><circle cx="4" cy="5" r="1.2" fill="{OCHRE}"/></g>'
    if kind == "flow":
        return f'<g transform="translate({x},{y})"><circle cx="4" cy="12" r="3.5" fill="{color}"/><circle cx="20" cy="6" r="3.5" fill="{OCHRE}"/><circle cx="20" cy="19" r="3.5" fill="{color}"/><path d="M7.5 11L16.5 6.8M7.5 13.5L16.5 18" stroke="{color}" stroke-width="1.8"/></g>'
    if kind == "grid":
        return f'<g transform="translate({x},{y})"><rect x="1" y="2" width="9" height="9" rx="2" fill="{color}"/><rect x="13" y="2" width="9" height="9" rx="2" fill="{color}" fill-opacity="0.45"/><rect x="1" y="14" width="9" height="9" rx="2" fill="{color}" fill-opacity="0.45"/><rect x="13" y="14" width="9" height="9" rx="2" fill="{OCHRE}"/></g>'
    if kind == "play":
        return f'<g transform="translate({x},{y})"><rect x="0" y="4" width="24" height="17" rx="4" fill="{color}" fill-opacity="0.16" stroke="{color}" stroke-width="1.8"/><polygon points="9,8.5 17,12.5 9,16.5" fill="{color}"/></g>'
    return f'<g transform="translate({x},{y})"><polygon points="12,1 23,7 12,13 1,7" fill="{color}" fill-opacity="0.35" stroke="{color}" stroke-width="1.4"/><polygon points="1,7 12,13 12,24 1,18" fill="{color}" fill-opacity="0.6"/><polygon points="23,7 12,13 12,24 23,18" fill="{color}"/></g>'


def render_hero(contrib, fonts):
    """3D-layered editorial hero with natural linen-paper studio portrait."""
    portrait_uri = load_art_uri("portrait_linen.jpg")
    out = [
        svg_open(900, 372, fonts, title="Gajanan Raje — Aspiring Data Analyst, Python, SQL, Power BI, Applied AI"),
        f'<defs><clipPath id="v3PClip"><rect x="614" y="42" width="236" height="264" rx="4"/></clipPath></defs>',
        card_3d_frame(900, 372, accent=TEAL, r=12, fill=CANVAS),
        f'<text x="48" y="64" class="m" font-size="10.5" fill="{TEAL}" letter-spacing="1.4">TYBCA · MGM&apos;S COLLEGE OF COMPUTER SCIENCE &amp; IT, NANDED</text>',
        f'<text x="46" y="134" class="d" font-size="56" fill="{INK}">Gajanan Raje</text>',
        f'<line x1="48" y1="154" x2="558" y2="154" stroke="{TEAL}" stroke-width="2"/>',
        f'<text x="48" y="192" class="b" font-size="16" font-weight="700" fill="{TEAL}">Aspiring Data Analyst  |  Python  |  SQL  |  Power BI  |  Applied AI</text>',
        f'<text x="48" y="232" class="b" font-size="13.5" fill="{MUTED}">Turning raw datasets into clear, honest business insights through</text>',
        f'<text x="48" y="254" class="b" font-size="13.5" fill="{MUTED}">data cleaning, exploratory analysis, SQL querying, and readable</text>',
        f'<text x="48" y="276" class="b" font-size="13.5" fill="{MUTED}">dashboards — while exploring practical Applied AI workflows.</text>',
        f'<line x1="48" y1="306" x2="558" y2="306" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="48" y="332" class="m" font-size="10" fill="{DIM}">PRIMARY: DATA ANALYTICS</text>',
        f'<text x="240" y="332" class="m" font-size="10" fill="{OCHRE}">·</text>',
        f'<text x="258" y="332" class="m" font-size="10" fill="{DIM}">SECONDARY: APPLIED AI</text>',
        # Clean matted portrait plate (zero detached floating shadow)
        f'<rect x="606" y="34" width="252" height="280" rx="4" fill="{SURFACE}" stroke="{RULE}" stroke-width="1"/>',
        f'<rect x="614" y="42" width="236" height="264" rx="2" fill="{SUBTLE}"/>',
    ]
    if portrait_uri:
        out.append(f'<image href="{portrait_uri}" x="614" y="42" width="236" height="264" preserveAspectRatio="xMidYMin slice" clip-path="url(#v3PClip)"/>')
    out += [
        f'<rect x="614" y="42" width="236" height="264" fill="none" stroke="{INK}" stroke-opacity="0.1" stroke-width="1"/>',
        f'<text x="732" y="336" text-anchor="middle" class="m" font-size="9.5" fill="{DIM}" letter-spacing="1.2">PORTFOLIO · 2027</text>',
        sample_badge(contrib.get("sample"), x=748, y=12),
        "</svg>",
    ]
    return "".join(out)


def render_about(fonts):
    """Clean editorial About Me card preserving the exact verified personal bio."""
    out = [
        svg_open(
            900,
            190,
            fonts,
            title="About Me — Gajanan Raje, TYBCA student at MGM's College of Computer Science & IT, Nanded",
            font_keys=("sans", "mono"),
        ),
        card_3d_frame(900, 190, accent=TEAL, r=8, fill=SURFACE),
        f'<text x="36" y="34" class="m" font-size="10.5" fill="{TEAL}" letter-spacing="1.2">ABOUT ME</text>',
        f'<line x1="36" y1="48" x2="864" y2="48" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="36" y="80" class="b" font-size="14" fill="{MUTED}">I am <tspan font-weight="700" fill="{INK}">Gajanan Raje</tspan>, a TYBCA student at <tspan font-weight="700" fill="{INK}">MGM&apos;s College of Computer Science &amp; IT, Nanded</tspan>.</text>',
        f'<text x="36" y="106" class="b" font-size="14" fill="{MUTED}">My primary focus is <tspan font-weight="700" fill="{INK}">Data Analytics</tspan> — cleaning datasets, running exploratory data analysis, writing</text>',
        f'<text x="36" y="132" class="b" font-size="14" fill="{MUTED}">SQL queries, and building clear visualizations that answer real business questions. My secondary</text>',
        f'<text x="36" y="158" class="b" font-size="14" fill="{MUTED}">interest is <tspan font-weight="700" fill="{INK}">Applied AI</tspan>, exploring practical AI workflows that support analysis without replacing statistical rigor.</text>',
        "</svg>",
    ]
    return "".join(out)


def render_focus_card(idx, title, status, desc, color, icon_kind, fonts):
    """Individual clickable 3D-layered Area of Focus card (wrapped in <a> inside README.md)."""
    badge_bg = TEAL_SF if status in ("PRIMARY", "SECONDARY") else (OCHRE_SF if status == "FUTURE FOCUS" else SUBTLE)
    badge_fg = TEAL if status in ("PRIMARY", "SECONDARY") else (OCHRE if status == "FUTURE FOCUS" else MUTED)
    out = [
        svg_open(216, 158, fonts, title=f"{title} ({status}): {desc}"),
        card_3d_frame(216, 158, accent=color, r=8, fill=SURFACE),
        focus_icon(icon_kind, color, x=18, y=20),
        f'<rect x="116" y="20" width="82" height="19" rx="3" fill="{badge_bg}"/>',
        f'<text x="157" y="33" text-anchor="middle" class="m" font-size="7.6" fill="{badge_fg}">{esc(status)}</text>',
        f'<text x="18" y="72" class="d" font-size="13.5" fill="{INK}">{esc(title)}</text>',
    ]
    for j, ln in enumerate(wrap_text(desc, max_chars=27, max_lines=2)):
        out.append(f'<text x="18" y="{94 + j * 16}" class="b" font-size="10.4" fill="{MUTED}">{esc(ln)}</text>')
    out += [
        f'<line x1="18" y1="126" x2="194" y2="126" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="18" y="142" class="m" font-size="8.6" fill="{color}">EXPLORE</text>',
        f'<path d="M178 138.5h12m-4 -3.5l4 3.5 -4 3.5" stroke="{color}" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round" fill="none"'
        + ("" if STATIC else ' style="animation:nudge 4.5s infinite"') + "/>",
        "</svg>",
    ]
    return "".join(out)


def _icon_data_uri(filename, mime):
    p = ROOT / "assets" / "icons" / filename
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def render_skills(fonts):
    row1 = [("Python", "python"), ("SQL", "sql"), ("Pandas", "pandas"), ("NumPy", "numpy"), ("Excel", "excel"), ("Power BI", "powerbi")]
    row2 = [("Matplotlib", "matplotlib"), ("Seaborn", "seaborn_img"), ("Jupyter", "jupyter_img"), ("Git", "git"), ("GitHub", "github")]
    seaborn_uri = _icon_data_uri("seaborn.png", "image/png")
    jupyter_uri = _icon_data_uri("jupyter.svg", "image/svg+xml")

    def draw_icon(cx, iy, key):
        if key == "seaborn_img":
            return f'<image href="{seaborn_uri}" x="{cx+43}" y="{iy-3}" width="42" height="42" preserveAspectRatio="xMidYMid meet"/>'
        if key == "jupyter_img":
            return f'<image href="{jupyter_uri}" x="{cx+44}" y="{iy-2}" width="40" height="40" preserveAspectRatio="xMidYMid meet"/>'
        return f'<g transform="translate({cx+45},{iy}) scale(1.36)">{ICONS[key]}</g>'

    out = [
        svg_open(900, 304, fonts, title="Core Data Analytics Skills — Python, SQL, Pandas, NumPy, Excel, Power BI, Matplotlib, Seaborn, Jupyter, Git, GitHub"),
        card_3d_frame(900, 304, accent=TEAL, r=8, fill=SURFACE),
        f'<text x="32" y="36" class="m" font-size="10.5" fill="{TEAL}" letter-spacing="1.2">CORE ANALYTICS STACK</text>',
        f'<text x="32" y="66" class="d" font-size="22" fill="{INK}">Tools &amp; Libraries</text>',
        f'<line x1="32" y1="82" x2="868" y2="82" stroke="{RULE}" stroke-width="1"/>',
    ]
    for i, (label, key) in enumerate(row1):
        cx = 32 + i * 140
        out += [
            f'<rect x="{cx}" y="98" width="128" height="82" rx="6" fill="{CANVAS}" stroke="{RULE}" stroke-width="1"/>',
            draw_icon(cx, 110, key),
            f'<text x="{cx+64}" y="168" text-anchor="middle" class="b" font-size="11.5" font-weight="700" fill="{INK}">{esc(label)}</text>',
        ]
    start_x2 = 32 + 70
    for i, (label, key) in enumerate(row2):
        cx = start_x2 + i * 140
        out += [
            f'<rect x="{cx}" y="196" width="128" height="82" rx="6" fill="{CANVAS}" stroke="{RULE}" stroke-width="1"/>',
            draw_icon(cx, 208, key),
            f'<text x="{cx+64}" y="266" text-anchor="middle" class="b" font-size="11.5" font-weight="700" fill="{INK}">{esc(label)}</text>',
        ]
    out.append("</svg>")
    return "".join(out)


def render_repo(repo_data, index, fonts, sample=False):
    accent = TEAL if index % 2 == 1 else OCHRE
    name = repo_data.get("name", "Repository")
    desc = repo_data.get("description") or "No description provided on GitHub."
    lang = repo_data.get("language") or "Not specified"
    lang_color = repo_data.get("language_color") or accent
    stars = int(repo_data.get("stars", 0))
    title_lines = wrap_repo_name(name, max_chars=23, max_lines=3)
    desc_lines = wrap_text(desc, max_chars=34, max_lines=3 if len(title_lines) <= 2 else 2)
    art_file, dark_mat = PROJECT_ART.get(index, ("", False))
    art_uri = load_art_uri(art_file)
    p = f"r3_{index}"

    out = [
        svg_open(440, 246, fonts, title=f"Project 0{index}: {name} — {lang}, {stars} stars"),
        f'<defs><clipPath id="{p}Clip"><rect x="254" y="46" width="166" height="148" rx="6"/></clipPath></defs>',
        card_3d_frame(440, 246, accent=accent, r=8, fill=SURFACE),
        f'<text x="20" y="29" class="m" font-size="9.5" fill="{accent}" letter-spacing="1.0">PROJECT 0{index}</text>',
        f'<circle cx="288" cy="25" r="3.6" fill="{esc(lang_color)}"/>',
        f'<text x="298" y="29" class="m" font-size="9.2" fill="{DIM}">{esc(lang[:18])}</text>',
        f'<line x1="20" y1="38" x2="418" y2="38" stroke="{RULE}" stroke-width="1"/>',
    ]
    t_sz = 14.5 if len(title_lines) >= 3 else 15.5
    t_st = 18 if len(title_lines) >= 3 else 20
    for j, ln in enumerate(title_lines):
        out.append(f'<text x="20" y="{64 + j * t_st}" class="d" font-size="{t_sz}" fill="{INK}">{esc(ln)}</text>')
    dy = 64 + len(title_lines) * t_st + 10
    for j, ln in enumerate(desc_lines):
        out.append(f'<text x="20" y="{dy + j * 16}" class="b" font-size="10.8" fill="{MUTED}">{esc(ln)}</text>')
    mat_bg = "#131A26" if dark_mat else CANVAS
    out.append(f'<rect x="253" y="45" width="168" height="150" rx="6" fill="{mat_bg}" stroke="{RULE}" stroke-width="1"/>')
    if art_uri:
        out.append(f'<image href="{art_uri}" x="254" y="46" width="166" height="148" preserveAspectRatio="xMidYMid slice" clip-path="url(#{p}Clip)"/>')
    out += [
        f'<line x1="20" y1="204" x2="418" y2="204" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="20" y="226" class="m" font-size="10" fill="{DIM}">★ {stars}</text>',
        f'<text x="384" y="226" text-anchor="end" class="m" font-size="9.4" fill="{accent}">VIEW REPOSITORY</text>',
        f'<path d="M396 222h14m-4 -4l4 4 -4 4" stroke="{accent}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" fill="none"'
        + ("" if STATIC else ' style="animation:nudge 4.5s infinite"') + "/>",
        sample_badge(sample, x=298, y=10),
        "</svg>",
    ]
    return "".join(out)


def render_workflow(fonts):
    steps = [
        ("01", "Business\nQuestion"),
        ("02", "Data\nCollection"),
        ("03", "Data\nCleaning"),
        ("04", "EDA &\nStatistics"),
        ("05", "SQL\nAnalysis"),
        ("06", "Visual-\nization"),
        ("07", "Insights &\nReporting"),
    ]
    out = [
        svg_open(900, 208, fonts, title="Data Analytics Workflow — Business Question through Insights and Reporting"),
        card_3d_frame(900, 208, accent=TEAL, r=8, fill=SURFACE),
        f'<text x="32" y="34" class="m" font-size="11" fill="{TEAL}" letter-spacing="1.2">ANALYTICS WORKFLOW</text>',
        f'<text x="32" y="62" class="d" font-size="23" fill="{INK}">From Business Question to Clear Insights</text>',
        f'<line id="wfLine" x1="88" y1="120" x2="808" y2="120" stroke="{TEAL_LT}" stroke-width="2.2" stroke-dasharray="5,5"'
        + ("" if STATIC else ' style="animation:dash 1.8s linear infinite"') + "/>",
    ]
    if not STATIC:
        out.append(
            f'<circle r="4.5" fill="{OCHRE}"><animateMotion dur="5.5s" repeatCount="indefinite">'
            '<mpath href="#wfLine"/></animateMotion></circle>'
        )
    for i, (num, label) in enumerate(steps):
        cx = 88 + i * 120
        col = OCHRE if i in (0, 6) else TEAL
        out += [
            f'<rect x="{cx-50}" y="88" width="100" height="60" rx="6" fill="{CANVAS}" stroke="{col}" stroke-width="1.3"/>',
            f'<circle cx="{cx}" cy="88" r="11.5" fill="{col}"/>',
            f'<text x="{cx}" y="92" text-anchor="middle" class="m" font-size="9.8" fill="#FFFFFF">{num}</text>',
        ]
        parts = label.split("\n")
        out.append(f'<text x="{cx}" y="116" text-anchor="middle" class="b" font-size="11.8" font-weight="700" fill="{INK}">{esc(parts[0])}</text>')
        out.append(f'<text x="{cx}" y="132" text-anchor="middle" class="b" font-size="11.8" font-weight="700" fill="{INK}">{esc(parts[1])}</text>')
    out.append(f'<text x="448" y="182" text-anchor="middle" class="m" font-size="11" fill="{MUTED}">Optional AI-assisted exploration where helpful.</text>')
    out.append("</svg>")
    return "".join(out)


def render_city(fonts):
    art_uri = load_art_uri("city_daylight.jpg")
    districts = [("Data Analysis", TEAL), ("Agriculture & Retail", OCHRE), ("EDA & Statistics", TEAL_MID), ("SQL & BI", INK), ("Applied AI", TEAL)]
    out = [
        svg_open(900, 452, fonts, title="Analytics District — Realistic daylight architectural visualization of core focus areas"),
        f'<defs><clipPath id="v3CityClip"><rect x="1" y="64" width="892" height="332"/></clipPath></defs>',
        card_3d_frame(900, 452, accent=TEAL, r=8, fill=CANVAS),
        f'<rect x="1" y="4" width="892" height="60" fill="{SURFACE}"/>',
        f'<line x1="1" y1="64" x2="893" y2="64" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="32" y="29" class="m" font-size="10" fill="{TEAL}" letter-spacing="1.2">ANALYTICS DISTRICT · VISUAL METAPHOR</text>',
        f'<text x="32" y="52" class="d" font-size="20" fill="{INK}">Structured Areas of Focus</text>',
    ]
    if art_uri:
        out.append(f'<image href="{art_uri}" x="1" y="64" width="892" height="332" preserveAspectRatio="xMidYMid slice" clip-path="url(#v3CityClip)"/>')
    out += [
        f'<rect x="1" y="396" width="892" height="50" fill="{SURFACE}"/>',
        f'<line x1="1" y1="396" x2="893" y2="396" stroke="{RULE}" stroke-width="1"/>',
    ]
    for i, (lbl, col) in enumerate(districts):
        cx = 88 + i * 178
        out += [
            f'<circle cx="{cx-46}" cy="422" r="3.8" fill="{col}"/>',
            f'<text x="{cx-36}" y="426" class="m" font-size="10" fill="{MUTED}">{esc(lbl)}</text>',
        ]
    out.append("</svg>")
    return "".join(out)


def render_learning_ai(fonts):
    """Editorial Data Analytics & Applied AI Workspace visual (zero buildings, zero fake stats/text)."""
    focus_items = [
        ("Data Analytics", TEAL),
        ("Python & Pandas", TEAL_MID),
        ("SQL & Exploration", INK),
        ("Power BI & Viz", OCHRE),
        ("Applied AI Workflows", TEAL),
    ]
    out = [
        svg_open(
            900,
            420,
            fonts,
            title="Learning & Applied AI Workspace — Data Analytics, Python and Pandas, SQL exploration, Power BI visualization, and Applied AI workflows",
            font_keys=("serif", "sans", "mono"),
        ),
        "<defs>"
        f'<pattern id="laDotGrid" width="20" height="20" patternUnits="userSpaceOnUse"><circle cx="10" cy="10" r="1" fill="{STRONG}" fill-opacity="0.45"/></pattern>'
        "</defs>",
        card_3d_frame(900, 420, accent=TEAL, r=8, fill=CANVAS),
        # Header strip
        f'<rect x="1" y="4" width="898" height="60" fill="{SURFACE}"/>',
        f'<line x1="1" y1="64" x2="899" y2="64" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="32" y="29" class="m" font-size="10" fill="{TEAL}" letter-spacing="1.2">LEARNING &amp; APPLIED AI · WORKSPACE VISUAL</text>',
        f'<text x="32" y="52" class="d" font-size="20" fill="{INK}">Data Analytics &amp; AI-Assisted Workflows</text>',
        # Subtle dot-grid paper surface
        f'<rect x="1" y="65" width="898" height="299" fill="url(#laDotGrid)"/>',
        # Connecting workflow paths behind cards
        f'<path id="laFlow1" d="M274 176 C290 176 290 176 306 176" fill="none" stroke="{TEAL_LT}" stroke-width="1.8" stroke-dasharray="4,4"'
        + ("" if STATIC else ' style="animation:dash 2.2s linear infinite"') + "/>",
        f'<path id="laFlow2" d="M604 146 C620 146 620 146 636 146" fill="none" stroke="{TEAL_LT}" stroke-width="1.8" stroke-dasharray="4,4"'
        + ("" if STATIC else ' style="animation:dash 2.2s linear infinite"') + "/>",
        f'<path id="laFlow3" d="M604 276 C620 276 620 276 636 276" fill="none" stroke="{OCHRE}" stroke-opacity="0.7" stroke-width="1.8" stroke-dasharray="4,4"'
        + ("" if STATIC else ' style="animation:dash 2.6s linear infinite"') + "/>",
        f'<path d="M746 202 L746 218" fill="none" stroke="{STRONG}" stroke-width="1.6" stroke-dasharray="3,3"/>',
        # Subtle animated signal dots along connectors (fade smoothly at edges so never half-clipped)
        ("" if STATIC else (
            f'<circle r="3" fill="{TEAL}" opacity="0"><animateMotion dur="3.4s" repeatCount="indefinite"><mpath href="#laFlow1"/></animateMotion><animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.2;0.8;1" dur="3.4s" repeatCount="indefinite"/></circle>'
            f'<circle r="3" fill="{TEAL_MID}" opacity="0"><animateMotion dur="3.8s" begin="0.8s" repeatCount="indefinite"><mpath href="#laFlow2"/></animateMotion><animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.2;0.8;1" dur="3.8s" begin="0.8s" repeatCount="indefinite"/></circle>'
            f'<circle r="3" fill="{OCHRE}" opacity="0"><animateMotion dur="4.2s" begin="1.4s" repeatCount="indefinite"><mpath href="#laFlow3"/></animateMotion><animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.2;0.8;1" dur="4.2s" begin="1.4s" repeatCount="indefinite"/></circle>'
        )),
        # === PANEL 1: Python & Pandas Notebook ===
        f'<rect x="44" y="96" width="230" height="236" rx="8" fill="{SURFACE}" stroke="{STRONG}" stroke-width="1"/>',
        f'<rect x="44" y="96" width="230" height="3" rx="1.5" fill="{TEAL_MID}"/>',
        f'<rect x="44" y="99" width="230" height="26" fill="{SUBTLE}" fill-opacity="0.55"/>',
        f'<line x1="44" y1="125" x2="274" y2="125" stroke="{RULE}" stroke-width="1"/>',
        f'<circle cx="60" cy="112" r="3.2" fill="{RULE}"/>',
        f'<circle cx="72" cy="112" r="3.2" fill="{STRONG}"/>',
        f'<circle cx="84" cy="112" r="3.2" fill="{TEAL_LT}"/>',
        f'<text x="258" y="116" text-anchor="end" class="m" font-size="8.6" fill="{DIM}" letter-spacing="0.8">PYTHON · PANDAS</text>',
        # Abstract notebook code cell bars (zero fake code/text)
        f'<rect x="60" y="140" width="198" height="62" rx="5" fill="{CANVAS}" stroke="{RULE}" stroke-width="1"/>',
        f'<rect x="60" y="140" width="3.5" height="62" rx="1.5" fill="{TEAL}"/>',
        f'<rect x="74" y="152" width="46" height="5" rx="2.5" fill="{TEAL}"/>',
        f'<rect x="126" y="152" width="74" height="5" rx="2.5" fill="{STRONG}"/>',
        f'<rect x="74" y="166" width="28" height="5" rx="2.5" fill="{OCHRE}"/>',
        f'<rect x="108" y="166" width="96" height="5" rx="2.5" fill="{TEAL_LT}"/>',
        f'<rect x="74" y="180" width="60" height="5" rx="2.5" fill="{MUTED}" fill-opacity="0.55"/>',
        f'<rect x="140" y="180" width="42" height="5" rx="2.5" fill="{STRONG}"/>',
        # Clean DataFrame table grid (4 columns x 4 rows)
        f'<rect x="60" y="216" width="198" height="96" rx="5" fill="{SURFACE}" stroke="{RULE}" stroke-width="1"/>',
        f'<rect x="60" y="216" width="198" height="24" rx="4" fill="{TEAL_SF}"/>',
        f'<rect x="60" y="264" width="198" height="24" fill="{CANVAS}"/>',
        f'<line x1="60" y1="240" x2="258" y2="240" stroke="{RULE}" stroke-width="1"/>',
        f'<line x1="60" y1="264" x2="258" y2="264" stroke="{RULE}" stroke-width="0.8"/>',
        f'<line x1="60" y1="288" x2="258" y2="288" stroke="{RULE}" stroke-width="0.8"/>',
        f'<line x1="109" y1="216" x2="109" y2="312" stroke="{RULE}" stroke-width="0.8"/>',
        f'<line x1="159" y1="216" x2="159" y2="312" stroke="{RULE}" stroke-width="0.8"/>',
        f'<line x1="208" y1="216" x2="208" y2="312" stroke="{RULE}" stroke-width="0.8"/>',
        # Subtle cell header marks & mini data bars inside DataFrame
        f'<rect x="69" y="226" width="28" height="4.5" rx="2" fill="{TEAL}" fill-opacity="0.75"/>',
        f'<rect x="119" y="226" width="28" height="4.5" rx="2" fill="{TEAL}" fill-opacity="0.75"/>',
        f'<rect x="169" y="226" width="28" height="4.5" rx="2" fill="{TEAL}" fill-opacity="0.75"/>',
        f'<rect x="218" y="226" width="28" height="4.5" rx="2" fill="{TEAL}" fill-opacity="0.75"/>',
        f'<rect x="69" y="250" width="24" height="4" rx="2" fill="{STRONG}"/>',
        f'<rect x="119" y="250" width="30" height="4" rx="2" fill="{TEAL_LT}"/>',
        f'<rect x="169" y="250" width="20" height="4" rx="2" fill="{STRONG}"/>',
        f'<rect x="218" y="250" width="28" height="4" rx="2" fill="{OCHRE}" fill-opacity="0.8"/>',
        f'<rect x="69" y="274" width="28" height="4" rx="2" fill="{STRONG}"/>',
        f'<rect x="119" y="274" width="18" height="4" rx="2" fill="{TEAL_MID}" fill-opacity="0.8"/>',
        f'<rect x="169" y="274" width="28" height="4" rx="2" fill="{TEAL_LT}"/>',
        f'<rect x="218" y="274" width="22" height="4" rx="2" fill="{STRONG}"/>',
        f'<rect x="69" y="298" width="22" height="4" rx="2" fill="{STRONG}"/>',
        f'<rect x="119" y="298" width="28" height="4" rx="2" fill="{STRONG}"/>',
        f'<rect x="169" y="298" width="24" height="4" rx="2" fill="{OCHRE}" fill-opacity="0.75"/>',
        f'<rect x="218" y="298" width="30" height="4" rx="2" fill="{TEAL}" fill-opacity="0.8"/>',
        # === PANEL 2 (CENTER HERO): Power BI & Visualization Dashboard ===
        f'<rect x="306" y="88" width="298" height="248" rx="8" fill="{SURFACE}" stroke="{STRONG}" stroke-width="1.2"/>',
        f'<rect x="306" y="88" width="298" height="3.5" rx="1.5" fill="{TEAL}"/>',
        f'<text x="326" y="114" class="m" font-size="8.8" fill="{TEAL}" letter-spacing="1.0">DATA VISUALIZATION · POWER BI</text>',
        f'<circle cx="570" cy="110" r="3" fill="{TEAL}"/>',
        f'<circle cx="581" cy="110" r="3" fill="{OCHRE}"/>',
        f'<line x1="326" y1="124" x2="584" y2="124" stroke="{RULE}" stroke-width="1"/>',
        # Combo Bar + Trend Chart
        f'<rect x="326" y="136" width="258" height="100" rx="5" fill="{CANVAS}" stroke="{RULE}" stroke-width="1"/>',
        f'<line x1="342" y1="158" x2="568" y2="158" stroke="{RULE}" stroke-width="0.7" stroke-dasharray="2,3"/>',
        f'<line x1="342" y1="184" x2="568" y2="184" stroke="{RULE}" stroke-width="0.7" stroke-dasharray="2,3"/>',
        f'<line x1="342" y1="216" x2="568" y2="216" stroke="{STRONG}" stroke-width="1"/>',
        f'<rect x="352" y="190" width="26" height="26" rx="2.5" fill="{TEAL_SF}" stroke="{TEAL_LT}" stroke-width="0.8"/>',
        f'<rect x="392" y="176" width="26" height="40" rx="2.5" fill="{TEAL_LT}"/>',
        f'<rect x="432" y="166" width="26" height="50" rx="2.5" fill="{TEAL_MID}"/>',
        f'<rect x="472" y="150" width="26" height="66" rx="2.5" fill="{TEAL}"/>',
        f'<rect x="512" y="160" width="26" height="56" rx="2.5" fill="{OCHRE}"/>',
        # Trend polyline & markers
        f'<polyline points="365,184 405,170 445,162 485,146 525,155" fill="none" stroke="{INK}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>',
        f'<circle cx="365" cy="184" r="3" fill="{SURFACE}" stroke="{INK}" stroke-width="1.5"/>',
        f'<circle cx="405" cy="170" r="3" fill="{SURFACE}" stroke="{INK}" stroke-width="1.5"/>',
        f'<circle cx="445" cy="162" r="3" fill="{SURFACE}" stroke="{INK}" stroke-width="1.5"/>',
        f'<circle cx="485" cy="146" r="3.5" fill="{OCHRE}" stroke="{SURFACE}" stroke-width="1.2"/>',
        f'<circle cx="525" cy="155" r="3" fill="{SURFACE}" stroke="{INK}" stroke-width="1.5"/>',
        # Bottom-left mini donut breakdown
        f'<rect x="326" y="248" width="122" height="72" rx="5" fill="{CANVAS}" stroke="{RULE}" stroke-width="1"/>',
        f'<circle cx="366" cy="284" r="22" fill="none" stroke="{TEAL_SF}" stroke-width="8"/>',
        f'<circle cx="366" cy="284" r="22" fill="none" stroke="{TEAL}" stroke-width="8" stroke-dasharray="62 76" transform="rotate(-90 366 284)"/>',
        f'<circle cx="366" cy="284" r="22" fill="none" stroke="{OCHRE}" stroke-width="8" stroke-dasharray="28 110" stroke-dashoffset="-62" transform="rotate(-90 366 284)"/>',
        f'<circle cx="366" cy="284" r="22" fill="none" stroke="{TEAL_LT}" stroke-width="8" stroke-dasharray="22 116" stroke-dashoffset="-90" transform="rotate(-90 366 284)"/>',
        f'<circle cx="404" cy="272" r="3" fill="{TEAL}"/><rect x="411" y="270" width="24" height="4" rx="2" fill="{STRONG}"/>',
        f'<circle cx="404" cy="284" r="3" fill="{OCHRE}"/><rect x="411" y="282" width="18" height="4" rx="2" fill="{STRONG}"/>',
        f'<circle cx="404" cy="296" r="3" fill="{TEAL_LT}"/><rect x="411" y="294" width="22" height="4" rx="2" fill="{STRONG}"/>',
        # Bottom-right mini scatter / correlation chart
        f'<rect x="462" y="248" width="122" height="72" rx="5" fill="{CANVAS}" stroke="{RULE}" stroke-width="1"/>',
        f'<line x1="478" y1="262" x2="478" y2="306" stroke="{STRONG}" stroke-width="1"/>',
        f'<line x1="478" y1="306" x2="570" y2="306" stroke="{STRONG}" stroke-width="1"/>',
        f'<line x1="482" y1="300" x2="564" y2="266" stroke="{TEAL_LT}" stroke-width="1.3" stroke-dasharray="3,2"/>',
        f'<circle cx="488" cy="298" r="3" fill="{TEAL}"/>',
        f'<circle cx="498" cy="290" r="2.8" fill="{TEAL_MID}"/>',
        f'<circle cx="512" cy="294" r="2.8" fill="{TEAL}"/>',
        f'<circle cx="520" cy="281" r="3.2" fill="{OCHRE}"/>',
        f'<circle cx="534" cy="284" r="2.8" fill="{TEAL_MID}"/>',
        f'<circle cx="546" cy="272" r="3" fill="{TEAL}"/>',
        f'<circle cx="558" cy="268" r="3.2" fill="{OCHRE}"/>',
        # === PANEL 3 (TOP-RIGHT): SQL & Relational Database ===
        f'<rect x="636" y="88" width="220" height="114" rx="8" fill="{SURFACE}" stroke="{STRONG}" stroke-width="1"/>',
        f'<rect x="636" y="88" width="220" height="3" rx="1.5" fill="{INK}"/>',
        f'<text x="654" y="112" class="m" font-size="8.6" fill="{INK}" letter-spacing="0.9">SQL &amp; EXPLORATION</text>',
        # Isometric stacked database cylinder
        f'<path d="M664 166 v14 a24 8 0 0 0 48 0 v-14 z" fill="{TEAL}" stroke="{SURFACE}" stroke-width="1"/>',
        f'<path d="M664 150 v14 a24 8 0 0 0 48 0 v-14 z" fill="{TEAL_MID}" stroke="{SURFACE}" stroke-width="1"/>',
        f'<path d="M664 134 v14 a24 8 0 0 0 48 0 v-14 z" fill="{TEAL_LT}" stroke="{SURFACE}" stroke-width="1"/>',
        f'<ellipse cx="688" cy="134" rx="24" ry="8" fill="{TEAL_SF}" stroke="{TEAL}" stroke-width="1.2"/>',
        # Minimal query-bar representation beside DB
        f'<rect x="728" y="130" width="108" height="58" rx="4" fill="{CANVAS}" stroke="{RULE}" stroke-width="1"/>',
        f'<rect x="738" y="141" width="32" height="4.5" rx="2" fill="{TEAL}"/>',
        f'<rect x="774" y="141" width="44" height="4.5" rx="2" fill="{STRONG}"/>',
        f'<rect x="738" y="155" width="24" height="4.5" rx="2" fill="{OCHRE}"/>',
        f'<rect x="766" y="155" width="58" height="4.5" rx="2" fill="{TEAL_LT}"/>',
        f'<rect x="738" y="169" width="48" height="4.5" rx="2" fill="{STRONG}"/>',
        f'<rect x="790" y="169" width="28" height="4.5" rx="2" fill="{TEAL_MID}" fill-opacity="0.7"/>',
        # === PANEL 4 (BOTTOM-RIGHT): Applied AI Workflows ===
        f'<rect x="636" y="218" width="220" height="118" rx="8" fill="{SURFACE}" stroke="{STRONG}" stroke-width="1"/>',
        f'<rect x="636" y="218" width="220" height="3" rx="1.5" fill="{OCHRE}"/>',
        f'<text x="654" y="242" class="m" font-size="8.6" fill="{OCHRE}" letter-spacing="0.9">APPLIED AI WORKFLOWS</text>',
        # Connected node-graph cluster
        f'<line x1="680" y1="266" x2="746" y2="288" stroke="{RULE}" stroke-width="1.6"/>',
        f'<line x1="680" y1="312" x2="746" y2="288" stroke="{RULE}" stroke-width="1.6"/>',
        f'<line x1="812" y1="266" x2="746" y2="288" stroke="{RULE}" stroke-width="1.6"/>',
        f'<line x1="812" y1="312" x2="746" y2="288" stroke="{RULE}" stroke-width="1.6"/>',
        f'<line x1="680" y1="266" x2="812" y2="266" stroke="{RULE}" stroke-width="1" stroke-dasharray="3,3"/>',
        f'<line x1="680" y1="312" x2="812" y2="312" stroke="{RULE}" stroke-width="1" stroke-dasharray="3,3"/>',
        f'<circle cx="680" cy="266" r="10" fill="{TEAL_SF}" stroke="{TEAL}" stroke-width="1.5"/>',
        f'<circle cx="680" cy="266" r="3.5" fill="{TEAL}"/>',
        f'<circle cx="680" cy="312" r="10" fill="{CANVAS}" stroke="{INK}" stroke-width="1.4"/>',
        f'<circle cx="680" cy="312" r="3.5" fill="{INK}"/>',
        f'<circle cx="812" cy="266" r="10" fill="{TEAL_SF}" stroke="{TEAL_MID}" stroke-width="1.5"/>',
        f'<circle cx="812" cy="266" r="3.5" fill="{TEAL_MID}"/>',
        f'<circle cx="812" cy="312" r="10" fill="{OCHRE_SF}" stroke="{OCHRE}" stroke-width="1.5"/>',
        f'<circle cx="812" cy="312" r="3.5" fill="{OCHRE}"/>',
        # Central Applied AI node
        f'<circle cx="746" cy="288" r="17" fill="{OCHRE_SF}" stroke="{OCHRE}" stroke-width="1.6"'
        + ("" if STATIC else ' style="animation:pulse 3.8s ease-in-out infinite"') + "/>",
        f'<path d="M746 278 C747 284 750 287 756 288 C750 289 747 292 746 298 C745 292 742 289 736 288 C742 287 745 284 746 278 Z" fill="{OCHRE}"/>',
        # Footer legend strip
        f'<rect x="1" y="364" width="898" height="55" fill="{SURFACE}"/>',
        f'<line x1="1" y1="364" x2="899" y2="364" stroke="{RULE}" stroke-width="1"/>',
    ]
    for i, (lbl, col) in enumerate(focus_items):
        cx = 90 + i * 172
        out += [
            f'<circle cx="{cx-48}" cy="392" r="4" fill="{col}"/>',
            f'<text x="{cx-38}" y="396" class="m" font-size="9.8" fill="{MUTED}">{esc(lbl)}</text>',
        ]
    out.append("</svg>")
    return "".join(out)


def render_monthly(contrib, fonts):
    months = (contrib.get("months") or [])[-12:]
    if len(months) < 12:
        months = [{"month": "—", "count": 0}] * (12 - len(months)) + months
    vals = [int(m.get("count", 0)) for m in months]
    mx = max(vals + [1])
    best = max(vals) if vals else 0
    bi = vals.index(best) if best > 0 else -1
    out = [
        svg_open(900, 300, fonts, title=f"Monthly GitHub activity distribution — peak month {best} events"),
        card_3d_frame(900, 300, accent=TEAL, r=8, fill=SURFACE),
        f'<text x="32" y="34" class="m" font-size="11" fill="{TEAL}" letter-spacing="1.2">MONTHLY DISTRIBUTION</text>',
        f'<text x="32" y="64" class="d" font-size="24" fill="{INK}">Monthly Activity</text>',
        f'<text x="862" y="60" text-anchor="end" class="m" font-size="11" fill="{OCHRE}">■ PEAK MONTH</text>',
        f'<line x1="32" y1="78" x2="862" y2="78" stroke="{RULE}" stroke-width="1"/>',
    ]
    base_y, max_h = 238, 130
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        gy = base_y - max_h * frac
        if frac > 0:
            out.append(f'<line x1="74" y1="{gy:.1f}" x2="848" y2="{gy:.1f}" stroke="{SUBTLE}" stroke-width="1"/>')
        out.append(f'<text x="62" y="{gy+4:.1f}" text-anchor="end" class="m" font-size="11.5" fill="{MUTED}">{int(round(mx * frac))}</text>')
    out.append(f'<line x1="74" y1="{base_y}" x2="848" y2="{base_y}" stroke="{STRONG}" stroke-width="1.2"/>')
    for i, m in enumerate(months):
        v = int(m.get("count", 0))
        cx = 104 + i * 64
        h = max(3, max_h * v / mx) if v > 0 else 2
        y = base_y - h
        col = OCHRE if (i == bi and best > 0) else (TEAL if v > 0 else SUBTLE)
        out.append(f'<rect x="{cx-16}" y="{y:.1f}" width="32" height="{h:.1f}" rx="3" fill="{col}"/>')
        if v > 0:
            out.append(f'<circle cx="{cx}" cy="{y:.1f}" r="4.5" fill="{col}" stroke="{SURFACE}" stroke-width="1.5"/>')
            out.append(f'<text x="{cx}" y="{max(98, y-10):.1f}" text-anchor="middle" class="m" font-size="12.5" font-weight="700" fill="{OCHRE if i == bi else INK}">{v}</text>')
        out.append(f'<text x="{cx}" y="264" text-anchor="middle" class="m" font-size="12" fill="{INK if i == bi else MUTED}">{esc(str(m.get("month",""))[-3:])}</text>')
    out += [sample_badge(contrib.get("sample")), "</svg>"]
    return "".join(out)


def render_dashboard(contrib, fonts):
    """Clean GitHub Activity Dashboard summary — ZERO mention of 'Snake'."""
    days = contrib.get("recent_days") or contrib.get("year_days") or []
    total = sum(int(d.get("count", 0)) for d in days)
    year_total = int(contrib.get("year_total", 0))
    year = contrib.get("year", date.today().year)
    active = int(contrib.get("active_days", 0))
    cur_s = int(contrib.get("current_streak", 0))
    max_s = int(contrib.get("longest_streak", 0))
    b = contrib.get("busiest_day") or {}
    items = [
        ("12-MO TOTAL", f"{total:,}", "contributions", TEAL),
        (f"{year} YTD", f"{year_total:,}", "year to date", INK),
        ("ACTIVE DAYS", f"{active:,}", "with commits", TEAL_MID),
        ("STREAK", f"{cur_s}d", f"longest {max_s}d", INK),
        ("BUSIEST DAY", f"{b.get('count', 0)}", str(b.get("date", "—")), OCHRE),
    ]
    out = [
        svg_open(900, 148, fonts, title=f"GitHub Activity Dashboard — {total} rolling 12-month contributions, {active} active days"),
        card_3d_frame(900, 148, accent=TEAL, r=8, fill=SURFACE),
        f'<text x="32" y="34" class="m" font-size="11" fill="{TEAL}" letter-spacing="1.2">GITHUB ACTIVITY SUMMARY</text>',
        f'<text x="862" y="34" text-anchor="end" class="m" font-size="10.5" fill="{DIM}">CACHED GRAPHQL DATA</text>',
    ]
    for i, (lbl, val, sub, col) in enumerate(items):
        x = 32 + i * 168
        out += [
            f'<rect x="{x}" y="48" width="156" height="72" rx="6" fill="{CANVAS}" stroke="{RULE}" stroke-width="1"/>',
            f'<rect x="{x}" y="48" width="38" height="3" fill="{col}"/>',
            f'<text x="{x+14}" y="70" class="m" font-size="9.5" fill="{MUTED}">{esc(lbl)}</text>',
            f'<text x="{x+14}" y="96" class="d" font-size="22" fill="{INK}">{esc(val)}</text>',
            f'<text x="{x+14}" y="112" class="m" font-size="9.2" fill="{col}">{esc(sub)}</text>',
        ]
    out += [sample_badge(contrib.get("sample"), x=612, y=14), "</svg>"]
    return "".join(out)


def render_contributions(contrib, fonts):
    """Restored classic square-cell GitHub contribution grid styled to AURA v3.3 tokens."""
    days = contrib.get("recent_days") or contrib.get("year_days") or []
    recent_total = sum(int(d.get("count", 0)) for d in days)
    year_total = int(contrib.get("year_total", 0))
    year = contrib.get("year", date.today().year)
    out = [
        svg_open(
            900,
            260,
            fonts,
            title=f"GitHub contribution graph: {recent_total:,} contributions (last 12 mo), {year} YTD: {year_total:,}",
            font_keys=("serif", "mono"),
        ),
        card_3d_frame(900, 260, accent=TEAL, r=8, fill=SURFACE),
        f'<text x="34" y="42" class="d" font-size="23" fill="{INK}">Contribution graph</text>',
        f'<text x="34" y="60" class="m" font-size="9.8" fill="{MUTED}">ROLLING 12 MONTHS · {year} YTD: {year_total:,}</text>',
        f'<text x="866" y="43" text-anchor="end" class="d" font-size="23" fill="{TEAL}">{recent_total:,}</text>',
        f'<text x="866" y="60" text-anchor="end" class="m" font-size="9.8" fill="{MUTED}">contributions (last 12 mo)</text>',
        f'<line x1="34" y1="73" x2="866" y2="73" stroke="{RULE}" stroke-width="1"/>',
    ]
    parsed = []
    for item in days:
        try:
            parsed.append((date.fromisoformat(item["date"]), int(item.get("count", 0))))
        except (KeyError, ValueError, TypeError):
            continue
    parsed.sort(key=lambda pair: pair[0])
    if parsed:
        ws = parsed[0][0] - timedelta(days=parsed[0][0].weekday())
        ox, oy, step, cell = 64, 102, 15, 12
        for row, lbl in [(0, "Mon"), (2, "Wed"), (4, "Fri")]:
            out.append(f'<text x="54" y="{oy+row*step+10}" text-anchor="end" class="m" font-size="9.5" fill="{MUTED}">{lbl}</text>')
        last_x, seen = -100, set()
        for dt, _ in parsed:
            ym = (dt.year, dt.month)
            if ym not in seen and dt.day <= 7:
                mx = ox + ((dt - ws).days // 7) * step
                if mx - last_x >= 34 and mx <= 838:
                    out.append(f'<text x="{mx}" y="93" class="m" font-size="10" fill="{MUTED}">{dt.strftime("%b")}</text>')
                    last_x, seen = mx, seen | {ym}
        for dt, count in parsed:
            col, row = (dt - ws).days // 7, dt.weekday()
            if col > 52:
                continue
            out.append(f'<rect x="{ox+col*step}" y="{oy+row*step}" width="{cell}" height="{cell}" rx="2.5" fill="{heat_color(count)}"/>')
        out.append(f'<text x="64" y="232" class="m" font-size="9.8" fill="{DIM}">{parsed[0][0].strftime("%b %d, %Y")} → {parsed[-1][0].strftime("%b %d, %Y")}</text>')
        lx = 708
        out.append(f'<text x="{lx-10}" y="232" text-anchor="end" class="m" font-size="10" fill="{MUTED}">Less</text>')
        for i, sw in enumerate(HEAT):
            out.append(f'<rect x="{lx+i*16}" y="221" width="12" height="12" rx="2.5" fill="{sw}"/>')
        out.append(f'<text x="{lx+84}" y="232" class="m" font-size="10" fill="{MUTED}">More</text>')
    out += [sample_badge(contrib.get("sample")), "</svg>"]
    return "".join(out)


def render_footer(contrib, fonts):
    nodes = [
        ("Question", 110, 82, TEAL),
        ("Data", 280, 110, TEAL_MID),
        ("Analysis", 450, 74, OCHRE),
        ("Visuals", 620, 110, TEAL_MID),
        ("Insights", 790, 82, TEAL),
    ]
    out = [
        svg_open(900, 182, fonts, title="Gajanan Raje — Minimal analytical network closing footer"),
        card_3d_frame(900, 182, accent=TEAL, r=8, fill=CANVAS),
    ]
    pts = " ".join(f"{x},{y}" for _, x, y, _ in nodes)
    out.append(f'<polyline id="ftPath" points="{pts}" fill="none" stroke="{STRONG}" stroke-width="1.5"/>')
    out.append(f'<line x1="110" y1="82" x2="450" y2="74" stroke="{RULE}" stroke-width="1" stroke-dasharray="3,4"/>')
    out.append(f'<line x1="450" y1="74" x2="790" y2="82" stroke="{RULE}" stroke-width="1" stroke-dasharray="3,4"/>')
    if not STATIC:
        out.append(
            f'<circle r="3.4" fill="{OCHRE}"><animateMotion dur="7s" repeatCount="indefinite">'
            '<mpath href="#ftPath"/></animateMotion></circle>'
        )
    for lbl, nx, ny, col in nodes:
        out += [
            f'<circle cx="{nx}" cy="{ny}" r="9.5" fill="{SURFACE}" stroke="{col}" stroke-width="1.6"/>',
            f'<circle cx="{nx}" cy="{ny}" r="3.4" fill="{col}"/>',
            f'<text x="{nx}" y="{ny-18}" text-anchor="middle" class="m" font-size="9.5" fill="{MUTED}">{esc(lbl)}</text>',
        ]
    out += [
        f'<line x1="48" y1="140" x2="848" y2="140" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="48" y="162" class="d" font-size="13.5" fill="{INK}">Gajanan Raje</text>',
        f'<text x="162" y="162" class="m" font-size="9.8" fill="{DIM}">· Aspiring Data Analyst · Python · SQL · Power BI · Applied AI</text>',
        f'<text x="848" y="162" text-anchor="end" class="m" font-size="9.5" fill="{DIM}">© {contrib.get("year", date.today().year)}</text>',
        "</svg>",
    ]
    return "".join(out)


def render_divider():
    return "".join([
        svg_open(900, 16, fonts=None, decorative=True, font_keys=()),
        f'<line x1="0" y1="8" x2="432" y2="8" stroke="{RULE}" stroke-width="1"/>',
        f'<line x1="468" y1="8" x2="900" y2="8" stroke="{RULE}" stroke-width="1"/>',
        f'<polygon points="450,3 455,8 450,13 445,8" fill="{TEAL}"/>',
        "</svg>",
    ])


def validate_svg(path, content):
    root = ET.parse(path).getroot()
    if re.search(r"<\s*script\b", content, re.I):
        raise RuntimeError(f"Script tag found in {path}")
    for el in root.iter():
        for k, v in el.attrib.items():
            if k.endswith("href") and not (v.startswith("data:") or v.startswith("#")):
                raise RuntimeError(f"External href in {path}: {v}")


def update_readme_repo_block(pins):
    rp = ROOT / "README.md"
    if not rp.exists():
        return
    c = rp.read_text(encoding="utf-8")
    s, e = "<!-- GENERATED_REPO_CARDS_START -->", "<!-- GENERATED_REPO_CARDS_END -->"
    if s not in c or e not in c:
        return
    body = "\n".join(
        f'<a href="{esc(p["url"])}"><img src="cards/v3-repo-{i}.svg" width="49%" alt="{esc(p["name"])} project card"/></a>'
        for i, p in enumerate(pins, 1)
    ) if pins else "<p>No public pinned repositories found.</p>"
    rp.write_text(re.sub(re.escape(s) + r".*?" + re.escape(e), f"{s}\n{body}\n{e}", c, flags=re.S), encoding="utf-8")


def render_pillars(repos, fonts):
    """4 crisp summary pillars displaying verified total public repository count from data/repos.json."""
    total_repos = int(repos.get("public_repos", len(repos.get("pinned") or [])))
    featured = min(6, len(repos.get("pinned") or []))
    pillars = [
        ("01", "DATA ANALYTICS", "Cleaning & EDA", "Turning messy CSVs into structured findings.", TEAL),
        ("02", "TECHNICAL TOOLKIT", "Python, SQL & BI", "Core tools used across real coursework.", TEAL_MID),
        ("03", "PUBLIC REPOSITORIES", f"{total_repos} Public Repos", f"{featured} featured projects shown below.", OCHRE),
        ("04", "APPLIED AI INTERESTS", "Practical AI", "Learning AI-assisted analysis responsibly.", INK),
    ]
    out = [
        svg_open(900, 152, fonts, title=f"Core Analytics Expertise — {total_repos} public repositories ({featured} featured)"),
        card_3d_frame(900, 152, accent=TEAL, r=8, fill=SURFACE),
    ]
    for i, (num, tag, title, desc, col) in enumerate(pillars):
        x = i * 225
        if i > 0:
            out.append(f'<line x1="{x}" y1="24" x2="{x}" y2="128" stroke="{RULE}" stroke-width="1"/>')
        out += [
            f'<rect x="{x+24}" y="0.5" width="40" height="3" fill="{col}"/>',
            f'<text x="{x+24}" y="38" class="m" font-size="9.5" fill="{col}" letter-spacing="1.2">{num} / {esc(tag)}</text>',
            f'<text x="{x+24}" y="68" class="d" font-size="15.5" fill="{INK}">{esc(title)}</text>',
        ]
        for j, ln in enumerate(wrap_text(desc, max_chars=26, max_lines=2)):
            out.append(f'<text x="{x+24}" y="{96 + j * 18}" class="b" font-size="11.5" fill="{MUTED}">{esc(ln)}</text>')
    out.append("</svg>")
    return "".join(out)


def main():
    CARDS_DIR.mkdir(exist_ok=True)
    DATA_DIR.mkdir(exist_ok=True)
    contrib = load_json(DATA_DIR / "contributions.json", {"sample": True})
    repos = load_json(DATA_DIR / "repos.json", {"sample": True, "pinned": []})
    is_sample = bool(contrib.get("sample", True) or repos.get("sample", True))
    contrib["sample"] = repos["sample"] = is_sample

    fonts = load_fonts()
    specs = [
        ("v3-hero.svg", render_hero(contrib, fonts)),
        ("v3-about.svg", render_about(fonts)),
        ("v3-pillars.svg", render_pillars(repos, fonts)),
        ("v3-skills.svg", render_skills(fonts)),
        ("v3-workflow.svg", render_workflow(fonts)),
        ("v3-learning-ai.svg", render_learning_ai(fonts)),
        ("v3-monthly.svg", render_monthly(contrib, fonts)),
        ("v3-dashboard.svg", render_dashboard(contrib, fonts)),
        ("v3-contributions.svg", render_contributions(contrib, fonts)),
        ("v3-divider.svg", render_divider()),
    ]
    pins = (repos.get("pinned") or [])[:6]
    for i, r in enumerate(pins, 1):
        specs.append((f"v3-repo-{i}.svg", render_repo(r, i, fonts, sample=is_sample)))

    for fn, content in specs:
        targets = [(PREVIEW_DIR / "cards" / fn, content)] if STATIC else [(CARDS_DIR / fn, content), (PREVIEW_DIR / "cards" / fn, content)]
        for path, txt in targets:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(txt, encoding="utf-8")
            validate_svg(path, txt)

    if not STATIC:
        update_readme_repo_block(pins)

    # Preview HTML matching exact AURA v3.4 README structure
    repo_html = "".join(f'<img src="cards/v3-repo-{i}.svg" alt="{esc(p["name"])}">' for i, p in enumerate(pins, 1))
    ai_html = (
        '<section class="panel" id="ai-tools-preview">'
        '<div class="eyebrow">AI TOOLS</div>'
        '<div class="heading">Tools I Actually Use</div>'
        '<div class="quad">'
        '<div><img src="../assets/icons/chatgpt.svg" width="44" height="44" alt="ChatGPT / OpenAI"><strong>ChatGPT / OpenAI</strong><p>Understanding data analytics concepts, practicing SQL &amp; Python logic, and drafting clear project notes.</p></div>'
        '<div><img src="../assets/icons/claude.svg" width="44" height="44" alt="Claude"><strong>Claude</strong><p>Code review, debugging analysis scripts, and refining technical documentation for readability.</p></div>'
        '<div><img src="../assets/icons/antigravity.svg" width="44" height="44" alt="Google Antigravity"><strong>Google Antigravity</strong><p>Agentic coding workflows used to build, validate, and maintain this GitHub profile README.</p></div>'
        '<div><img src="../assets/icons/gemini.svg" width="44" height="44" alt="Google Gemini"><strong>Google Gemini</strong><p>Exploring analytical ideas, summarizing study material, and comparing approaches to data problems.</p></div>'
        '</div></section>'
    )
    connect_html = (
        '<section class="panel">'
        '<div class="heading center">Connect</div>'
        '<div class="tri">'
        '<div><img src="../assets/icons/github.svg" width="44" height="44" alt="GitHub"><strong class="teal">GitHub</strong><span>github.com/Gajanan-raje</span></div>'
        '<div><img src="../assets/icons/linkedin.svg" width="44" height="44" alt="LinkedIn"><strong class="teal">LinkedIn</strong><span>linkedin.com/in/gajanan-raje</span></div>'
        '<div><img src="../assets/icons/gmail.svg" width="44" height="44" alt="Gmail"><strong class="teal">Gmail</strong><span>rajegajanan5@gmail.com</span></div>'
        '</div></section>'
    )
    page = [
        '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Gajanan Raje — AURA v3.4 Preview</title>"
        "<style>body{background:#EAE6DC;margin:20px;font-family:sans-serif;color:#1C2120}"
        ".stack{max-width:900px;margin:auto;display:flex;flex-direction:column;gap:16px}"
        ".repos{display:grid;grid-template-columns:1fr 1fr;gap:16px}"
        ".panel{background:#FFFFFF;border:1px solid #DDD9CF;border-radius:8px;padding:22px 24px}"
        ".eyebrow{font-family:monospace;font-size:10px;color:#0F5C5C;letter-spacing:1.2px;margin-bottom:4px}"
        ".heading{font-family:Georgia,serif;font-size:20px;margin-bottom:14px}.center{text-align:center}"
        ".tri,.quad{display:grid;gap:16px;text-align:center;border-top:1px solid #DDD9CF;padding-top:16px}"
        ".tri{grid-template-columns:repeat(3,1fr)}.quad{grid-template-columns:repeat(4,1fr)}"
        ".tri img,.quad img{width:44px;height:44px;margin:0 auto 8px;display:block;object-fit:contain}"
        ".tri strong,.quad strong{display:block;font-size:14px}"
        ".tri strong.teal,.quad strong.teal{color:#0F5C5C}"
        ".tri p,.quad p{font-size:11.5px;color:#4A5452;margin:4px 0 0;line-height:1.4}"
        ".tri span,.quad span{font-size:11px;color:#6E7875;display:block;margin-top:2px}"
        ".stack>img,.repos img{max-width:100%;height:auto;display:block;width:100%}"
        "@media(max-width:640px){.repos,.tri,.quad{grid-template-columns:1fr}}</style>"
        '<main class="stack">'
        '<img id="hero-preview" src="cards/v3-hero.svg" alt="Hero">'
        '<img id="about-preview" src="cards/v3-about.svg" alt="About Me">'
        '<img src="cards/v3-pillars.svg" alt="Core Analytics Expertise">'
        '<img src="cards/v3-skills.svg" alt="Technical Skills">'
        f'{ai_html}'
        f'<section class="repos">{repo_html}</section>'
        '<img src="cards/v3-workflow.svg" alt="Analytics Workflow">'
        '<img id="learning-ai-preview" src="cards/v3-learning-ai.svg" alt="Learning &amp; Applied AI Workspace">'
        '<img src="cards/v3-monthly.svg" alt="Monthly Activity">'
        '<img src="cards/v3-dashboard.svg" alt="GitHub Activity Summary">'
        '<img src="cards/v3-contributions.svg" alt="Contribution graph">'
        f'{connect_html}'
        '</main>'
    ]
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    (PREVIEW_DIR / "index.html").write_text("".join(page), encoding="utf-8")
    print(f"Validated {len(specs)} AURA v3.4 SVG cards as XML. sample={is_sample} static={STATIC}")

    if os.getenv("SKIP_BROWSER") != "1":
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            browser = p.chromium.launch()
            shots = PREVIEW_DIR / "final"
            shots.mkdir(parents=True, exist_ok=True)
            pg = browser.new_page(viewport={"width": 1000, "height": 3400})
            pg.goto((PREVIEW_DIR / "index.html").resolve().as_uri())
            pg.wait_for_timeout(800)
            pg.screenshot(path=str(shots / "desktop.png"), full_page=True)
            mob = browser.new_page(viewport={"width": 390, "height": 2200})
            mob.goto((PREVIEW_DIR / "index.html").resolve().as_uri())
            mob.wait_for_timeout(700)
            mob.screenshot(path=str(shots / "mobile.png"), full_page=True)
            browser.close()
            print("Captured final desktop and 390px mobile screenshots.")


if __name__ == "__main__":
    main()
