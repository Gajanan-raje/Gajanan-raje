#!/usr/bin/env python3
"""Render AURA v2 — Pearl / Graphite / Violet / Cyan portfolio SVG suite.

Combines:
- Animated row-by-row ASCII portrait derived from assets/portrait.jpg
- Original 3D isometric floating logo platforms (Skills + AI Tools)
- 4 original isometric capability modules (ANALYZE, EXPLORE AI, BUILD, VISUALIZE)
- 6 bespoke isometric project illustrations from real data/repos.json
- From Idea to Production animated workflow (SMIL moving particles)
- Original 3D Developer City at night
- Animated Contribution Snake over real data/contributions.json (with static fallback)
- Real contribution heatmap & monthly activity chart
- Original animated spider-web-inspired network footer (separate from snake)

GitHub-safe SVG only: zero <script>, zero external href, reduced-motion & STATIC=1 support.
"""
import base64
import html
import json
import math
import os
import re
import subprocess
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
CARDS_DIR = ROOT / "cards"
ASSETS_DIR = ROOT / "assets"
PREVIEW_DIR = ROOT / "preview"

# Pearl / Graphite / Violet / Cyan palette
PEARL = "#F3F2F8"
PEARL_2 = "#EAE7F4"
PEARL_CYAN = "#E2F1F6"
GRAPHITE = "#181A22"
MUTED = "#5A5F72"
RULE = "#D6D2E4"
EMPTY_CELL = "#E4E1EE"
VIOLET = "#6D5DF6"
VIOLET_DEEP = "#4C1D95"
CYAN = "#0891B2"
CYAN_LIGHT = "#67E8F9"
SKY_DARK = "#0B1022"
SKY_MID = "#141A38"

STATIC = os.getenv("STATIC") == "1"


def esc(value):
    return html.escape(str(value), quote=True)


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default


def wrap_text(text, max_chars, max_lines=3):
    text = " ".join(str(text or "").split())
    if not text:
        return []
    words = text.split(" ")
    lines, cur = [], ""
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
    consumed = sum(len(l.split(" ")) for l in lines)
    if cur:
        if len(lines) == max_lines - 1 and consumed + 1 < len(words):
            tail = " ".join(words[consumed:])
            cur = tail[: max(0, max_chars - 1)].rstrip() + "…" if len(tail) > max_chars else tail
        lines.append(cur)
    return [(l[: max(0, max_chars - 1)].rstrip() + "…") if len(l) > max_chars else l for l in lines[:max_lines]]


def wrap_repo_name(name, max_chars=23, max_lines=2):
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
    return [l[: max_chars - 1] + "…" if len(l) > max_chars else l for l in lines]


def subset_font(key, path, family):
    from fontTools.ttLib import TTFont

    f = TTFont(path)
    names = f["name"].names
    fam = [x.toUnicode() for x in names if x.nameID == 1]
    sub = [x.toUnicode() for x in names if x.nameID == 2]
    italic = bool(f["OS/2"].fsSelection & 1) or bool(f["post"].italicAngle)
    if family not in fam or f["OS/2"].usWeightClass != 400 or italic or not any(x.lower() in ("book", "regular") for x in sub):
        raise RuntimeError(f"Wrong font metadata {path}: {fam}/{sub}")
    out = CARDS_DIR / f"{key}.woff"
    chars = (
        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
        "0123456789 .,;:!?@#&%+-_()/|[]{}'’“”\"<>~*\\/"
        "éèêàùçÉÀ•·—–→↗★…₹"
    )
    unicodes = ",".join(f"U+{ord(ch):04X}" for ch in sorted(set(chars)))
    subprocess.run(
        ["pyftsubset", path, "--output-file=" + str(out), "--flavor=woff", "--unicodes=" + unicodes, "--layout-features=*", "--name-IDs=*", "--name-languages=*"],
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
            "@keyframes rowIn{from{opacity:0;transform:translateY(2px)}to{opacity:1;transform:translateY(0)}}",
            "@keyframes floatA{0%,100%{transform:translateY(0px)}50%{transform:translateY(-6px)}}",
            "@keyframes floatB{0%,100%{transform:translateY(-4px)}50%{transform:translateY(4px)}}",
            "@keyframes breathe{0%,100%{opacity:1}50%{opacity:.55}}",
            "@keyframes twinkle{0%,100%{opacity:.25}50%{opacity:.95}}",
            "@keyframes dashMove{from{stroke-dashoffset:24}to{stroke-dashoffset:0}}",
            "@keyframes shine{0%,66%{transform:translateX(-150%)}90%,100%{transform:translateX(210%)}}",
            "@keyframes nudge{0%,80%,100%{transform:translateX(0)}88%{transform:translateX(3px)}94%{transform:translateX(0)}}",
            "@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}",
        ]
    return "".join(rules)


def svg_open(w, h, fonts=None, title=None, decorative=False, font_keys=("serif", "sans", "mono")):
    if decorative:
        a11y, title_el = ' aria-hidden="true"', ""
    else:
        a11y = ' role="img" aria-labelledby="svg-title"'
        title_el = f'<title id="svg-title">{esc(title or "Profile card")}</title>'
    style_el = f"<style><![CDATA[{style_block(fonts, font_keys)}]]></style>" if (font_keys and fonts) else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"{a11y}>{title_el}{style_el}'


def pearl_defs(p="p"):
    return (
        f'<linearGradient id="{p}Bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{PEARL}"/><stop offset="56%" stop-color="{PEARL_2}"/><stop offset="100%" stop-color="{PEARL_CYAN}"/>'
        "</linearGradient>"
        f'<linearGradient id="{p}Rim" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.95"/>'
        f'<stop offset="50%" stop-color="{VIOLET}" stop-opacity="0.22"/>'
        f'<stop offset="100%" stop-color="{CYAN}" stop-opacity="0.26"/>'
        "</linearGradient>"
        f'<linearGradient id="{p}Accent" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="{VIOLET}"/><stop offset="100%" stop-color="{CYAN}"/>'
        "</linearGradient>"
    )


def sample_badge(sample, x=748, y=14):
    if not sample:
        return ""
    return f'<rect x="{x}" y="{y}" width="128" height="22" rx="11" fill="{VIOLET}"/><text x="{x + 64}" y="{y + 15}" text-anchor="middle" class="m" font-size="10" fill="#FFFFFF">SAMPLE DATA</text>'


def get_recent_total(contrib):
    recent = contrib.get("recent_days") or []
    return sum(int(x.get("count", 0)) for x in recent) if recent else int(contrib.get("year_total", 0))


def build_ascii_rows(cols=66):
    """Convert assets/portrait.jpg into crisp, recognizable ASCII rows."""
    p = ASSETS_DIR / "portrait.jpg"
    if not p.exists():
        return ["(assets/portrait.jpg not found)"]
    im = Image.open(p).convert("L")
    w, h = im.size
    # Tighter portrait framing centered on face, collar & blazer shoulders
    im = im.crop((int(w * 0.08), int(h * 0.02), int(w * 0.92), int(h * 0.92)))
    im = im.filter(ImageFilter.UnsharpMask(radius=1.5, percent=120, threshold=3))
    im = ImageOps.autocontrast(im, cutoff=1)
    im = ImageEnhance.Contrast(im).enhance(1.55)
    rows = int(im.height / im.width * cols * 0.50)
    im_s = im.resize((cols, rows), Image.Resampling.LANCZOS)
    ramp = "@%#*+=-:. "
    px = list(im_s.getdata())
    return ["".join(ramp[int(px[r * cols + c] / 256 * len(ramp))] for c in range(cols)) for r in range(rows)]


# Official-style vector icon paths (28x28 coordinate space)
ICONS = {
    "python": '<path fill="#3776AB" d="M13.9 2C9.2 2 9.5 4.1 9.5 4.1v2.2h4.6v.7H7.7S3.7 6.5 3.7 11.3s3.4 4.6 3.4 4.6h2.1v-2.3s-.1-3.4 3.4-3.4h5.9s3.3.1 3.3-3.2V5.2S22.3 2 13.9 2z"/><path fill="#D4A63A" d="M14.1 25c4.7 0 4.4-2.1 4.4-2.1v-2.2h-4.6v-.7h6.4S24.3 20.5 24.3 15.7s-3.4-4.6-3.4-4.6h-2.1v2.3s.1 3.4-3.4 3.4H9.5s-3.3-.1-3.3 3.2v1.8S5.7 25 14.1 25z"/>',
    "pandas": '<rect x="5" y="3" width="3.5" height="7" rx="1" fill="#150458"/><rect x="5" y="12" width="3.5" height="3.5" rx="0.8" fill="#D4A63A"/><rect x="5" y="17" width="3.5" height="7" rx="1" fill="#150458"/><rect x="11.5" y="2" width="3.5" height="16" rx="1" fill="#150458"/><rect x="18" y="3" width="3.5" height="7" rx="1" fill="#150458"/><rect x="18" y="12" width="3.5" height="3.5" rx="0.8" fill="#E5483B"/><rect x="18" y="17" width="3.5" height="7" rx="1" fill="#150458"/>',
    "numpy": '<path fill="#4D77CF" d="M14 2L4 7.6v11.8L14 25l10-5.6V7.6L14 2z"/><path fill="#4DABCF" d="M14 12.2L8 8.7 14 5.2l6 3.5-6 3.5z"/>',
    "sql": '<ellipse cx="14" cy="7" rx="9" ry="3.5" fill="none" stroke="#0891B2" stroke-width="2.1"/><path fill="none" stroke="#0891B2" stroke-width="2.1" d="M5 7v14c0 2 4 3.5 9 3.5s9-1.5 9-3.5V7"/><path fill="none" stroke="#6D5DF6" stroke-width="2.1" d="M5 14c0 2 4 3.5 9 3.5s9-1.5 9-3.5"/>',
    "excel": '<rect x="3" y="4" width="22" height="19" rx="2.5" fill="#217346"/><path fill="none" stroke="#FFF" stroke-width="2.4" stroke-linecap="round" d="M8.5 9l6 9M14.5 9l-6 9"/>',
    "powerbi": '<rect x="4" y="14" width="5" height="10" rx="1.2" fill="#B88B1D"/><rect x="11.5" y="9" width="5" height="15" rx="1.2" fill="#D4A63A"/><rect x="19" y="3" width="5" height="21" rx="1.2" fill="#E8C252"/>',
    "matplotlib": '<circle cx="14" cy="14" r="10.5" fill="#F8F7FC" stroke="#0891B2" stroke-width="1.8"/><path fill="#6D5DF6" d="M14 14V4.5A9.5 9.5 0 0 1 22.8 10Z"/><path fill="#0891B2" d="M14 14l8.8-4A9.5 9.5 0 0 1 18 22Z"/><path fill="#A78BFA" d="M14 14l4 8A9.5 9.5 0 0 1 5.5 17.5Z"/>',
    "seaborn": '<path fill="#4C72B0" fill-opacity="0.32" stroke="#4C72B0" stroke-width="2" d="M2 20c3-8 6-12 12-12s9 4 12 12Z"/><path fill="none" stroke="#6D5DF6" stroke-width="2" d="M2 22c3-5 6-8 12-8s9 3 12 8"/>',
    "git": '<path fill="#C45C3E" d="M25 13L15 3a1.7 1.7 0 0 0-2.4 0l-3.8 3.8 2.8 2.8a2 2 0 0 1 2.4 2.4l2.7 2.7a2 2 0 1 1-1.2 1.2L13 13.4v6.7a2 2 0 1 1-1.6 0v-6.8a2 2 0 0 1-1.1-2.6L7.5 7.9 2.5 13a1.7 1.7 0 0 0 0 2.4l10 10a1.7 1.7 0 0 0 2.4 0l10-10a1.7 1.7 0 0 0 0-2.4z"/>',
    "github": '<path fill="#181A22" d="M14 2a12 12 0 0 0-3.8 23.4c.6.1.8-.3.8-.6v-2.2c-3.3.7-4-1.4-4-1.4-.6-1.4-1.3-1.8-1.3-1.8-1.1-.7.1-.7.1-.7 1.2.1 1.8 1.2 1.8 1.2 1.1 1.8 2.8 1.3 3.5 1 .1-.8.4-1.3.8-1.6-2.7-.3-5.5-1.3-5.5-6 0-1.3.5-2.4 1.2-3.2-.1-.3-.5-1.5.1-3.2 0 0 1-.3 3.3 1.2a11.5 11.5 0 0 1 6 0c2.3-1.5 3.3-1.2 3.3-1.2.7 1.7.2 2.9.1 3.2.8.8 1.2 1.9 1.2 3.2 0 4.6-2.8 5.6-5.5 5.9.4.4.8 1.1.8 2.2v3.3c0 .3.2.7.8.6A12 12 0 0 0 14 2z"/>',
    "html": '<path fill="#C45C3E" d="M4 3l1.8 20L14 25.5 22.2 23 24 3H4z"/><path fill="#FFF" d="M8.5 8h11l-.4 3H12l.2 2.4h6.6l-.7 6.2-4.1 1.2-4.1-1.2-.3-3h2.7l.1 1.3 1.6.4 1.6-.4.2-2.2H9L8.5 8z"/>',
    "css": '<path fill="#26649B" d="M4 3l1.8 20L14 25.5 22.2 23 24 3H4z"/><path fill="#FFF" d="M8.5 8h11l-.4 3H12l.2 2.4h6.6l-.7 6.2-4.1 1.2-4.1-1.2-.3-3h2.7l.1 1.3 1.6.4 1.6-.4.2-2.2H9L8.5 8z"/>',
    "chatgpt": '<circle cx="14" cy="14" r="10.5" fill="#10A37F" fill-opacity="0.16" stroke="#10A37F" stroke-width="2"/><path fill="none" stroke="#10A37F" stroke-width="1.8" d="M14 6.5l5 2.9v5.8L14 18l-5-2.8V9.4L14 6.5z"/><circle cx="14" cy="12.5" r="2.2" fill="#10A37F"/>',
    "claude": '<circle cx="14" cy="14" r="10.5" fill="#D97757" fill-opacity="0.16" stroke="#D97757" stroke-width="2"/><path stroke="#D97757" stroke-width="2" stroke-linecap="round" d="M14 6.5v15M6.5 14h15M8.7 8.7l10.6 10.6M19.3 8.7L8.7 19.3"/>',
    "gemini": '<path fill="#6D5DF6" d="M14 2c.6 6.4 5.6 11.4 12 12-6.4.6-11.4 5.6-12 12-.6-6.4-5.6-11.4-12-12 6.4-.6 11.4-5.6 12-12z"/>',
    "antigravity": '<circle cx="14" cy="14" r="10.5" fill="#0891B2" fill-opacity="0.16" stroke="#0891B2" stroke-width="2"/><path fill="none" stroke="#6D5DF6" stroke-width="2" stroke-linecap="round" d="M8 19l6-12 6 12M10.5 14.5h7"/><circle cx="14" cy="7" r="2" fill="#0891B2"/>',
}


def iso_platform(cx, cy, label, color, icon_body, w=54, d=25, h=16, float_cls="", delay=0.0):
    top = f"{cx},{cy-d} {cx+w},{cy} {cx},{cy+d} {cx-w},{cy}"
    left = f"{cx-w},{cy} {cx},{cy+d} {cx},{cy+d+h} {cx-w},{cy+h}"
    right = f"{cx+w},{cy} {cx},{cy+d} {cx},{cy+d+h} {cx+w},{cy+h}"
    anim = "" if (STATIC or not float_cls) else f' style="animation:{float_cls} 4.6s ease-in-out {delay:.2f}s infinite"'
    return (
        f'<ellipse cx="{cx}" cy="{cy+d+h+10}" rx="{w*0.7:.1f}" ry="6.5" fill="{GRAPHITE}" fill-opacity="0.08"/>'
        f'<g{anim}>'
        f'<polygon points="{left}" fill="{color}" fill-opacity="0.22" stroke="{color}" stroke-opacity="0.45" stroke-width="1"/>'
        f'<polygon points="{right}" fill="{color}" fill-opacity="0.38" stroke="{color}" stroke-opacity="0.45" stroke-width="1"/>'
        f'<polygon points="{top}" fill="#FFFFFF" fill-opacity="0.95" stroke="{color}" stroke-opacity="0.6" stroke-width="1.2"/>'
        f'<g transform="translate({cx-14},{cy-18})">{icon_body}</g>'
        f'</g>'
        f'<text x="{cx}" y="{cy+d+h+24}" text-anchor="middle" class="b" font-size="10.5" fill="{GRAPHITE}">{esc(label)}</text>'
    )


def render_hero(contrib, fonts):
    """Hero with 'Gajanan Raje' ONLY and row-by-row animated ASCII portrait (NO location text)."""
    rows = build_ascii_rows(cols=66)
    line_step = 7.4
    ascii_box_y = 32
    ascii_box_h = 336
    out = [
        svg_open(900, 400, fonts, title="Gajanan Raje — Animated ASCII portrait derived from real photograph", font_keys=("serif", "sans", "mono")),
        f'<defs>{pearl_defs("h")}<clipPath id="asciiClip"><rect x="524" y="{ascii_box_y}" width="332" height="{ascii_box_h}" rx="18"/></clipPath></defs>',
        '<rect width="900" height="400" rx="22" fill="url(#hBg)"/>',
        '<rect x="1" y="1" width="898" height="398" rx="21" fill="none" stroke="url(#hRim)" stroke-width="1.4"/>',
        # Soft ambient orbs
        f'<circle cx="140" cy="70" r="110" fill="{VIOLET}" fill-opacity="0.08"/>',
        f'<circle cx="760" cy="330" r="130" fill="{CYAN}" fill-opacity="0.09"/>',
        # Left: "Gajanan Raje" ONLY + brief intro (zero location text!)
        f'<text x="48" y="84" class="m" font-size="10.5" fill="{VIOLET}" letter-spacing="1.6">PORTFOLIO · DATA &amp; AI</text>',
        f'<text x="46" y="168" class="s" font-size="68" fill="{GRAPHITE}">Gajanan</text>',
        f'<text x="46" y="236" class="s" font-size="68" fill="url(#hAccent)">Raje</text>',
        '<rect x="48" y="256" width="86" height="3.5" rx="1.75" fill="url(#hAccent)"/>',
        f'<text x="48" y="294" class="b" font-size="15.5" fill="{MUTED}">Turning raw datasets into clear insights,</text>',
        f'<text x="48" y="317" class="b" font-size="15.5" fill="{MUTED}">interactive dashboards, and practical Python tools.</text>',
        # Right: Subtle frosted glass frame holding the animated ASCII portrait
        f'<rect x="516" y="{ascii_box_y-8}" width="348" height="{ascii_box_h+16}" rx="22" fill="#FFFFFF" fill-opacity="0.62" stroke="url(#hRim)" stroke-width="1.5"/>',
        f'<rect x="524" y="{ascii_box_y}" width="332" height="{ascii_box_h}" rx="18" fill="#FAF9FD" stroke="{RULE}" stroke-width="1"/>',
        '<g clip-path="url(#asciiClip)">',
    ]
    start_y = ascii_box_y + 20
    for i, line in enumerate(rows):
        anim = "" if STATIC else f' style="animation:rowIn 0.25s {0.06 + i * 0.022:.3f}s both"'
        out.append(
            f'<text x="536" y="{start_y + i * line_step:.1f}" class="m" font-size="6.1" fill="{GRAPHITE}" xml:space="preserve"{anim}>{esc(line)}</text>'
        )
    if not STATIC:
        out.append(
            f'<rect x="524" y="{ascii_box_y}" width="90" height="{ascii_box_h}" fill="#FFFFFF" opacity="0.28" '
            'style="animation:shine 7s ease-in-out 1.4s infinite"/>'
        )
    out += ["</g>", sample_badge(contrib.get("sample"), x=36, y=354), "</svg>"]
    return "".join(out)


def module_art(kind, cx, cy, color):
    if kind == "ANALYZE":
        return (
            f'<polygon points="{cx},{cy-24} {cx+28},{cy-10} {cx},{cy+4} {cx-28},{cy-10}" fill="{color}" fill-opacity="0.18" stroke="{color}" stroke-width="1.2"/>'
            f'<rect x="{cx-18}" y="{cy-8}" width="7" height="18" rx="1.5" fill="{color}" fill-opacity="0.55"/>'
            f'<rect x="{cx-5}" y="{cy-16}" width="7" height="26" rx="1.5" fill="{color}"/>'
            f'<rect x="{cx+8}" y="{cy-12}" width="7" height="22" rx="1.5" fill="{CYAN}"/>'
        )
    if kind == "EXPLORE AI":
        return (
            f'<polygon points="{cx},{cy-24} {cx+24},{cy-8} {cx},{cy+8} {cx-24},{cy-8}" fill="{CYAN}" fill-opacity="0.18" stroke="{CYAN}" stroke-width="1.2"/>'
            f'<line x1="{cx}" y1="{cy-20}" x2="{cx-14}" y2="{cy-4}" stroke="{VIOLET}" stroke-width="1.4"/>'
            f'<line x1="{cx}" y1="{cy-20}" x2="{cx+14}" y2="{cy-4}" stroke="{CYAN}" stroke-width="1.4"/>'
            f'<line x1="{cx-14}" y1="{cy-4}" x2="{cx+14}" y2="{cy-4}" stroke="{GRAPHITE}" stroke-opacity="0.35" stroke-width="1.2"/>'
            f'<circle cx="{cx}" cy="{cy-20}" r="5" fill="{VIOLET}"/>'
            f'<circle cx="{cx-14}" cy="{cy-4}" r="4.5" fill="{CYAN}"/>'
            f'<circle cx="{cx+14}" cy="{cy-4}" r="4.5" fill="{GRAPHITE}"/>'
        )
    if kind == "BUILD":
        return (
            f'<polygon points="{cx},{cy-22} {cx+24},{cy-10} {cx},{cy+2} {cx-24},{cy-10}" fill="{GRAPHITE}" fill-opacity="0.14" stroke="{GRAPHITE}" stroke-width="1.2"/>'
            f'<polygon points="{cx},{cy-14} {cx+22},{cy-3} {cx},{cy+8} {cx-22},{cy-3}" fill="{VIOLET}" fill-opacity="0.28" stroke="{VIOLET}" stroke-width="1.2"/>'
            f'<polygon points="{cx},{cy-6} {cx+20},{cy+4} {cx},{cy+14} {cx-20},{cy+4}" fill="{CYAN}" fill-opacity="0.4" stroke="{CYAN}" stroke-width="1.2"/>'
        )
    return (
        f'<polygon points="{cx},{cy-22} {cx+28},{cy-8} {cx},{cy+6} {cx-28},{cy-8}" fill="#7C3AED" fill-opacity="0.16" stroke="#7C3AED" stroke-width="1.2"/>'
        f'<polyline points="{cx-18},{cy-2} {cx-6},{cy-12} {cx+6},{cy-6} {cx+18},{cy-18}" fill="none" stroke="#7C3AED" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
        f'<circle cx="{cx+18}" cy="{cy-18}" r="4" fill="{CYAN}"/>'
    )


def render_module(key, label, sub, color, fonts):
    return "".join([
        svg_open(214, 198, fonts, title=f"{label}: {sub}", font_keys=("serif", "sans", "mono")),
        f'<defs>{pearl_defs("md"+key)}</defs>',
        f'<rect width="214" height="198" rx="18" fill="url(#md{key}Bg)"/>',
        f'<rect x="1" y="1" width="212" height="196" rx="17" fill="#FFFFFF" fill-opacity="0.52" stroke="url(#md{key}Rim)" stroke-width="1.3"/>',
        f'<rect x="22" y="1" width="54" height="3" rx="1.5" fill="{color}"/>',
        module_art(label, 107, 68, color),
        f'<text x="20" y="122" class="m" font-size="11.5" fill="{color}" letter-spacing="1.0">{esc(label)}</text>',
        f'<text x="20" y="148" class="b" font-size="12" fill="{GRAPHITE}">{esc(sub)}</text>',
        f'<line x1="20" y1="166" x2="194" y2="166" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="20" y="183" class="m" font-size="9" fill="{MUTED}">FOCUS MODULE</text>',
        f'<path d="M178 179h14m-4 -4l4 4 -4 4" stroke="{color}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" fill="none"'
        + ("" if STATIC else ' style="animation:nudge 4s infinite"') + "/>",
        "</svg>",
    ])


def render_skills_iso(fonts):
    row1 = [("Python", VIOLET, "python"), ("Pandas", "#4F46E5", "pandas"), ("NumPy", CYAN, "numpy"), ("SQL", CYAN, "sql"), ("Excel", "#217346", "excel"), ("Power BI", "#B88B1D", "powerbi")]
    row2 = [("Matplotlib", CYAN, "matplotlib"), ("Seaborn", VIOLET, "seaborn"), ("Git", "#C45C3E", "git"), ("GitHub", GRAPHITE, "github"), ("HTML", "#C45C3E", "html"), ("CSS", "#26649B", "css")]
    parts = [
        svg_open(900, 310, fonts, title="Technical Skills — 12 floating 3D isometric technology platforms", font_keys=("serif", "sans", "mono")),
        f'<defs>{pearl_defs("sk")}</defs>',
        '<rect width="900" height="310" rx="20" fill="url(#skBg)"/>',
        '<rect x="1" y="1" width="898" height="308" rx="19" fill="none" stroke="url(#skRim)" stroke-width="1.3"/>',
        f'<text x="32" y="34" class="m" font-size="10" fill="{CYAN}" letter-spacing="1.4">04 · ANIMATED TECH STACK</text>',
        f'<text x="32" y="60" class="s" font-size="24" fill="{GRAPHITE}">Floating 3D Technology Platforms</text>',
    ]
    for i, (n, c, k) in enumerate(row1):
        parts.append(iso_platform(92 + i * 143, 126 if i % 2 == 0 else 112, n, c, ICONS[k], float_cls="floatA" if i % 2 == 0 else "floatB", delay=i * 0.28))
    for i, (n, c, k) in enumerate(row2):
        parts.append(iso_platform(92 + i * 143, 240 if i % 2 == 1 else 226, n, c, ICONS[k], float_cls="floatB" if i % 2 == 0 else "floatA", delay=0.15 + i * 0.26))
    parts.append("</svg>")
    return "".join(parts)


def render_ai_tools(fonts):
    items = [("ChatGPT", "#10A37F", "chatgpt"), ("Claude", "#D97757", "claude"), ("Gemini", VIOLET, "gemini"), ("Google Antigravity", CYAN, "antigravity")]
    parts = [
        svg_open(900, 212, fonts, title="AI Tools Universe — ChatGPT, Claude, Gemini, Google Antigravity", font_keys=("serif", "sans", "mono")),
        f'<defs>{pearl_defs("ai")}</defs>',
        '<rect width="900" height="212" rx="20" fill="url(#aiBg)"/>',
        '<rect x="1" y="1" width="898" height="210" rx="19" fill="none" stroke="url(#aiRim)" stroke-width="1.3"/>',
        f'<ellipse cx="450" cy="134" rx="390" ry="44" fill="none" stroke="{VIOLET}" stroke-opacity="0.16" stroke-dasharray="6,6"/>',
        f'<text x="32" y="34" class="m" font-size="10" fill="{VIOLET}" letter-spacing="1.4">05 · AI TOOLS UNIVERSE</text>',
        f'<text x="32" y="59" class="s" font-size="23" fill="{GRAPHITE}">AI Tools I Actually Use</text>',
    ]
    for i, (n, c, k) in enumerate(items):
        parts.append(iso_platform(136 + i * 209, 134 if i % 2 == 0 else 120, n, c, ICONS[k], w=68, d=27, h=17, float_cls="floatA" if i % 2 == 0 else "floatB", delay=i * 0.35))
    parts.append("</svg>")
    return "".join(parts)


def project_iso_art(index, cx=365, cy=118):
    """6 original bespoke isometric mini-illustrations, one per pinned repository."""
    if index == 1:  # Agriculture terraces
        return (
            f'<polygon points="{cx},{cy+22} {cx+46},{cy} {cx},{cy-22} {cx-46},{cy}" fill="#D1FAE5" stroke="#059669" stroke-width="1"/>'
            f'<rect x="{cx-28}" y="{cy-8}" width="12" height="22" rx="2" fill="#10B981"/>'
            f'<rect x="{cx-8}" y="{cy-24}" width="12" height="38" rx="2" fill="{CYAN}"/>'
            f'<rect x="{cx+12}" y="{cy-16}" width="12" height="30" rx="2" fill="{VIOLET}"/>'
        )
    if index == 2:  # Supermarket receipt + sales bars
        return (
            f'<polygon points="{cx},{cy+22} {cx+46},{cy} {cx},{cy-22} {cx-46},{cy}" fill="#E0F2FE" stroke="{CYAN}" stroke-width="1"/>'
            f'<rect x="{cx-24}" y="{cy-28}" width="32" height="40" rx="3" fill="#FFFFFF" stroke="{GRAPHITE}" stroke-opacity="0.35" stroke-width="1"/>'
            f'<line x1="{cx-18}" y1="{cy-18}" x2="{cx+2}" y2="{cy-18}" stroke="{MUTED}" stroke-width="1.5"/>'
            f'<line x1="{cx-18}" y1="{cy-10}" x2="{cx+2}" y2="{cy-10}" stroke="{CYAN}" stroke-width="1.5"/>'
            f'<rect x="{cx+14}" y="{cy-16}" width="12" height="28" rx="2" fill="{VIOLET}"/>'
        )
    if index == 3:  # EDA scatter + distribution
        return (
            f'<polygon points="{cx},{cy+22} {cx+46},{cy} {cx},{cy-22} {cx-46},{cy}" fill="#EDE9FE" stroke="{VIOLET}" stroke-width="1"/>'
            f'<path d="M{cx-32} {cy+4} Q{cx} {cy-36} {cx+32} {cy+4}" fill="{VIOLET}" fill-opacity="0.22" stroke="{VIOLET}" stroke-width="2"/>'
            f'<circle cx="{cx-16}" cy="{cy-6}" r="3.5" fill="{CYAN}"/>'
            f'<circle cx="{cx}" cy="{cy-18}" r="4" fill="{VIOLET}"/>'
            f'<circle cx="{cx+16}" cy="{cy-4}" r="3.5" fill="{GRAPHITE}"/>'
        )
    if index == 4:  # NumPy/Pandas tensor cube + grid
        return (
            f'<polygon points="{cx},{cy-30} {cx+24},{cy-18} {cx},{cy-6} {cx-24},{cy-18}" fill="#93C5FD" stroke="{CYAN}" stroke-width="1"/>'
            f'<polygon points="{cx-24},{cy-18} {cx},{cy-6} {cx},{cy+20} {cx-24},{cy+8}" fill="{VIOLET}" fill-opacity="0.7"/>'
            f'<polygon points="{cx+24},{cy-18} {cx},{cy-6} {cx},{cy+20} {cx+24},{cy+8}" fill="{CYAN}" fill-opacity="0.75"/>'
        )
    if index == 5:  # SQL cylinder + Excel sheet
        return (
            f'<ellipse cx="{cx-14}" cy="{cy-16}" rx="16" ry="7" fill="#CFFAFE" stroke="{CYAN}" stroke-width="1.4"/>'
            f'<path d="M{cx-30} {cy-16}v22c0 4 7 7 16 7s16-3 16-7v-22" fill="{CYAN}" fill-opacity="0.28" stroke="{CYAN}" stroke-width="1.4"/>'
            f'<rect x="{cx+8}" y="{cy-22}" width="26" height="32" rx="3" fill="#DCFCE7" stroke="#217346" stroke-width="1.2"/>'
            f'<path stroke="#217346" stroke-width="1" d="M{cx+8} {cy-12}h26M{cx+8} {cy-2}h26M{cx+21} {cy-22}v32"/>'
        )
    return (  # Python modular code blocks
        f'<polygon points="{cx},{cy-26} {cx+28},{cy-12} {cx},{cy+2} {cx-28},{cy-12}" fill="#DBEAFE" stroke="{VIOLET}" stroke-width="1.2"/>'
        f'<polygon points="{cx},{cy-12} {cx+28},{cy+2} {cx},{cy+16} {cx-28},{cy+2}" fill="{VIOLET}" fill-opacity="0.28" stroke="{VIOLET}" stroke-width="1.2"/>'
        f'<polygon points="{cx},{cy+2} {cx+28},{cy+16} {cx},{cy+30} {cx-28},{cy+16}" fill="{CYAN}" fill-opacity="0.32" stroke="{CYAN}" stroke-width="1.2"/>'
    )


def render_repo(repo_data, index, fonts, sample=False):
    accent = VIOLET if index % 2 == 1 else CYAN
    name = repo_data.get("name", "Repository")
    desc = repo_data.get("description") or "No description provided on GitHub."
    lang = repo_data.get("language") or "Not specified"
    lang_color = repo_data.get("language_color") or accent
    stars = int(repo_data.get("stars", 0))
    title_lines = wrap_repo_name(name, max_chars=23, max_lines=2)
    desc_lines = wrap_text(desc, max_chars=40, max_lines=3)
    p = f"r{index}"

    out = [
        svg_open(440, 236, fonts, title=f"Project {index:02d}: {name} — {lang}, {stars} stars", font_keys=("serif", "sans", "mono")),
        f'<defs>{pearl_defs(p)}</defs>',
        f'<rect width="440" height="236" rx="16" fill="url(#{p}Bg)"/>',
        f'<rect x="1" y="1" width="438" height="234" rx="15" fill="#FFFFFF" fill-opacity="0.62" stroke="url(#{p}Rim)" stroke-width="1.2"/>',
        f'<rect x="22" y="1" width="60" height="3" rx="1.5" fill="{accent}"/>',
        f'<text x="22" y="29" class="m" font-size="9.5" fill="{accent}" letter-spacing="1.0">PROJECT 0{index}</text>',
        f'<circle cx="292" cy="25" r="3.5" fill="{esc(lang_color)}"/>',
        f'<text x="302" y="29" class="m" font-size="9.2" fill="{MUTED}">{esc(lang[:18])}</text>',
        f'<line x1="22" y1="40" x2="418" y2="40" stroke="{RULE}" stroke-width="1"/>',
    ]
    for j, line in enumerate(title_lines):
        out.append(f'<text x="22" y="{68 + j * 22}" class="s" font-size="17.5" fill="{GRAPHITE}">{esc(line)}</text>')
    dy = 68 + len(title_lines) * 22 + 8
    for j, line in enumerate(desc_lines):
        out.append(f'<text x="22" y="{dy + j * 16.5}" class="b" font-size="11.2" fill="{MUTED}">{esc(line)}</text>')
    out.append(project_iso_art(index, cx=364, cy=124))
    out += [
        f'<line x1="22" y1="190" x2="418" y2="190" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="22" y="213" class="m" font-size="10.5" fill="{GRAPHITE}">★ {stars}</text>',
        f'<text x="380" y="213" text-anchor="end" class="m" font-size="9.5" fill="{accent}">OPEN REPO</text>',
        f'<path d="M396 209h14m-4 -4l4 4 -4 4" stroke="{accent}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>',
        sample_badge(sample, x=290, y=10),
        "</svg>",
    ]
    return "".join(out)


def render_workflow(fonts):
    """From Idea to Production animated SVG workflow with moving SMIL particles."""
    steps = ["IDEA", "RESEARCH", "DATA / DESIGN", "BUILD", "TEST", "VISUALIZE", "SHARE"]
    out = [
        svg_open(900, 184, fonts, title="From Idea to Production — 7-stage workflow", font_keys=("serif", "sans", "mono")),
        f'<defs>{pearl_defs("wf")}</defs>',
        '<rect width="900" height="184" rx="20" fill="url(#wfBg)"/>',
        '<rect x="1" y="1" width="898" height="182" rx="19" fill="none" stroke="url(#wfRim)" stroke-width="1.3"/>',
        f'<text x="32" y="34" class="m" font-size="10" fill="{VIOLET}" letter-spacing="1.4">08 · FROM IDEA TO PRODUCTION</text>',
        f'<text x="32" y="58" class="s" font-size="22" fill="{GRAPHITE}">Workflow — How I Turn Ideas Into Shared Work</text>',
    ]
    coords = [(24 + i * 124, 102 if i % 2 == 0 else 82) for i in range(len(steps))]
    for i in range(len(steps) - 1):
        x1, y1 = coords[i]
        x2, y2 = coords[i + 1]
        col = VIOLET if i % 2 == 0 else CYAN
        d = f"M{x1+102} {y1+28} C{x1+116} {y1+28}, {x2-14} {y2+28}, {x2} {y2+28}"
        dash = "" if STATIC else ' style="animation:dashMove 1.4s linear infinite"'
        out.append(f'<path id="wfp{i}" d="{d}" fill="none" stroke="{col}" stroke-width="2" stroke-dasharray="6,4"{dash}/>')
        if not STATIC:
            out.append(
                f'<circle r="3.8" fill="{col}"><animateMotion dur="{1.8 + i*0.1:.2f}s" repeatCount="indefinite" begin="{i*0.25:.2f}s">'
                f'<mpath href="#wfp{i}"/></animateMotion></circle>'
            )
    for i, st in enumerate(steps):
        x, y = coords[i]
        col = VIOLET if i % 2 == 0 else CYAN
        out += [
            f'<rect x="{x}" y="{y}" width="102" height="56" rx="14" fill="#FFFFFF" fill-opacity="0.86" stroke="{col}" stroke-opacity="0.55" stroke-width="1.3"/>',
            f'<rect x="{x+20}" y="{y}" width="62" height="3" rx="1.5" fill="{col}"/>',
            f'<text x="{x+51}" y="{y+23}" text-anchor="middle" class="m" font-size="8.5" fill="{MUTED}">0{i+1}</text>',
            f'<text x="{x+51}" y="{y+40}" text-anchor="middle" class="b" font-size="9.5" fill="{GRAPHITE}">{esc(st)}</text>',
        ]
    out.append("</svg>")
    return "".join(out)


def city_building(cx, cy, w, d, h, top_c, left_c, right_c, win_c, label, idx):
    roof = f"{cx},{cy-d-h} {cx+w},{cy-h} {cx},{cy+d-h} {cx-w},{cy-h}"
    left = f"{cx-w},{cy-h} {cx},{cy+d-h} {cx},{cy+d} {cx-w},{cy}"
    right = f"{cx+w},{cy-h} {cx},{cy+d-h} {cx},{cy+d} {cx+w},{cy}"
    wins = []
    for row in range(1, max(2, h // 18)):
        wy = cy - row * 16
        for c in range(2):
            tw = "" if (STATIC or (row + c + idx) % 2) else f' style="animation:twinkle {2.8 + (row+idx)%3}s ease-in-out {(c+idx)*0.4:.1f}s infinite"'
            wx1 = cx - w + 10 + c * 16
            wins.append(f'<rect x="{wx1}" y="{wy}" width="7" height="9" rx="1" fill="{win_c}" fill-opacity="0.78" transform="skewY(25)" transform-origin="{wx1} {wy}"{tw}/>')
            wx2 = cx + 10 + c * 16
            wins.append(f'<rect x="{wx2}" y="{wy}" width="7" height="9" rx="1" fill="{win_c}" fill-opacity="0.58" transform="skewY(-25)" transform-origin="{wx2} {wy}"/>')
    return (
        f'<polygon points="{left}" fill="{left_c}" stroke="#FFFFFF" stroke-opacity="0.16" stroke-width="0.8"/>'
        f'<polygon points="{right}" fill="{right_c}" stroke="#FFFFFF" stroke-opacity="0.12" stroke-width="0.8"/>'
        f'<polygon points="{roof}" fill="{top_c}" stroke="#FFFFFF" stroke-opacity="0.28" stroke-width="1"/>'
        + "".join(wins)
        + f'<rect x="{cx-50}" y="{cy-d-h-24}" width="100" height="19" rx="9.5" fill="#0F1426" fill-opacity="0.86" stroke="{win_c}" stroke-opacity="0.65" stroke-width="0.9"/>'
        f'<text x="{cx}" y="{cy-d-h-11}" text-anchor="middle" class="m" font-size="8.2" fill="#F4F1EA">{esc(label)}</text>'
    )


def render_city(fonts):
    """Original 3D Developer City at night."""
    stars = "".join(
        f'<circle cx="{(i*97)%880+10}" cy="{(i*41)%90+10}" r="{0.9 if i%3 else 1.4}" fill="#E6E9FF" fill-opacity="{0.25+(i%5)*0.12:.2f}"'
        + ("" if (STATIC or i % 2) else f' style="animation:twinkle {2.5+(i%4)*0.8:.1f}s ease-in-out {(i%5)*0.3:.1f}s infinite"') + "/>"
        for i in range(30)
    )
    return "".join([
        svg_open(900, 300, fonts, title="3D Developer City — Isometric night skyline of core focus districts", font_keys=("serif", "mono")),
        f'<defs><linearGradient id="sky" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="{SKY_DARK}"/><stop offset="55%" stop-color="{SKY_MID}"/><stop offset="100%" stop-color="#0D2236"/></linearGradient></defs>',
        '<rect width="900" height="300" rx="20" fill="url(#sky)"/>',
        stars,
        f'<text x="32" y="34" class="m" font-size="10" fill="{CYAN_LIGHT}" letter-spacing="1.4">09 · 3D DEVELOPER CITY</text>',
        f'<text x="32" y="58" class="s" font-size="22" fill="#F4F1EA">Districts of My Work</text>',
        '<polygon points="450,126 845,222 450,288 55,222" fill="#171E38" stroke="#6D5DF6" stroke-opacity="0.38" stroke-width="1.2"/>',
        '<line x1="145" y1="202" x2="655" y2="274" stroke="#0891B2" stroke-opacity="0.5" stroke-width="2" stroke-dasharray="10,6"/>',
        '<line x1="745" y1="202" x2="255" y2="274" stroke="#6D5DF6" stroke-opacity="0.5" stroke-width="2" stroke-dasharray="10,6"/>',
        city_building(195, 212, 44, 22, 86, "#2E3563", "#1E2346", "#161A36", "#67E8F9", "Data Analytics", 1),
        city_building(330, 190, 42, 20, 108, "#3B2D6D", "#281E4D", "#1E163B", "#C4B5FD", "AI Exploration", 2),
        city_building(465, 218, 48, 24, 96, "#1E3A5F", "#152944", "#0F1E33", "#60A5FA", "Python Dev", 3),
        city_building(600, 196, 42, 20, 82, "#1F4452", "#16303B", "#10242C", "#22D3EE", "Web Dev", 4),
        city_building(728, 218, 44, 22, 74, "#402D5E", "#2C1E42", "#201631", "#A78BFA", "Projects", 5),
        "</svg>",
    ])


def render_snake(contrib, fonts):
    """Animated Contribution Snake traversing the REAL GitHub contribution grid (static fallback included)."""
    days = contrib.get("recent_days") or contrib.get("year_days") or []
    total = sum(int(d.get("count", 0)) for d in days)
    out = [
        svg_open(900, 214, fonts, title=f"Animated GitHub contribution snake over {total} real contributions", font_keys=("serif", "mono")),
        f'<defs>{pearl_defs("sn")}<linearGradient id="snakeGrad" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="{VIOLET}"/><stop offset="100%" stop-color="{CYAN}"/></linearGradient></defs>',
        '<rect width="900" height="214" rx="20" fill="url(#snBg)"/>',
        '<rect x="1" y="1" width="898" height="212" rx="19" fill="none" stroke="url(#snRim)" stroke-width="1.3"/>',
        f'<text x="32" y="34" class="m" font-size="10" fill="{VIOLET}" letter-spacing="1.4">CONTRIBUTION SNAKE · REAL CALENDAR</text>',
        f'<text x="868" y="34" text-anchor="end" class="m" font-size="10.5" fill="{CYAN}">{total:,} contributions (12 mo)</text>',
    ]
    parsed = []
    for item in days:
        try:
            parsed.append((date.fromisoformat(item["date"]), int(item.get("count", 0))))
        except (KeyError, ValueError, TypeError):
            continue
    parsed.sort(key=lambda pair: pair[0])

    if parsed:
        week_start = parsed[0][0] - timedelta(days=parsed[0][0].weekday())
        origin_x, origin_y, step, cell = 52, 62, 15, 11
        for dt, count in parsed:
            col = (dt - week_start).days // 7
            row = dt.weekday()
            if col > 52:
                continue
            color = EMPTY_CELL if count == 0 else "#A5F3FC" if count <= 2 else "#22D3EE" if count <= 5 else VIOLET if count <= 15 else VIOLET_DEEP
            out.append(f'<rect x="{origin_x+col*step}" y="{origin_y+row*step}" width="{cell}" height="{cell}" rx="2.5" fill="{color}"/>')

        # Winding snake path across active & grid rows
        path_d = (
            f"M{origin_x+5},{origin_y+5} H{origin_x+50*step+5} V{origin_y+2*step+5} "
            f"H{origin_x+8*step+5} V{origin_y+4*step+5} H{origin_x+50*step+5} V{origin_y+6*step+5} H{origin_x+5}"
        )
        out.append(f'<path id="snakeTrack" d="{path_d}" fill="none" stroke="url(#snakeGrad)" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" stroke-opacity="0.22"/>')
        if STATIC:
            out.append(f'<path d="{path_d}" fill="none" stroke="url(#snakeGrad)" stroke-width="5.5" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="150,1800" stroke-opacity="0.9"/>')
            out.append(f'<circle cx="{origin_x+50*step+5}" cy="{origin_y+4*step+5}" r="6" fill="{CYAN}" stroke="#FFFFFF" stroke-width="1.8"/>')
        else:
            out.append(
                f'<path d="{path_d}" fill="none" stroke="url(#snakeGrad)" stroke-width="6" stroke-linecap="round" stroke-linejoin="round" '
                'stroke-dasharray="140,2600" stroke-dashoffset="0">'
                '<animate attributeName="stroke-dashoffset" from="0" to="-2740" dur="14s" repeatCount="indefinite"/></path>'
            )
            for idx, (r, col) in enumerate([(6.2, CYAN), (4.6, "#38BDF8"), (3.5, VIOLET)]):
                out.append(
                    f'<circle r="{r}" fill="{col}" stroke="#FFFFFF" stroke-width="{"1.6" if idx==0 else "0"}">'
                    f'<animateMotion dur="14s" repeatCount="indefinite" begin="-{idx*0.09:.2f}s"><mpath href="#snakeTrack"/></animateMotion></circle>'
                )
        out.append(f'<text x="52" y="190" class="m" font-size="9.5" fill="{MUTED}">{parsed[0][0].strftime("%b %d, %Y")} → {parsed[-1][0].strftime("%b %d, %Y")}</text>')
    out += [sample_badge(contrib.get("sample")), "</svg>"]
    return "".join(out)


def render_contributions(contrib, fonts):
    days = contrib.get("recent_days") or contrib.get("year_days") or []
    recent_total = sum(int(d.get("count", 0)) for d in days)
    year_total = int(contrib.get("year_total", 0))
    year = contrib.get("year", date.today().year)
    out = [
        svg_open(900, 260, fonts, title=f"GitHub contribution graph: {recent_total:,} contributions (last 12 mo), {year} YTD: {year_total:,}", font_keys=("serif", "mono")),
        f'<defs>{pearl_defs("cg")}</defs>',
        '<rect width="900" height="260" rx="20" fill="url(#cgBg)"/>',
        '<rect x="1" y="1" width="898" height="258" rx="19" fill="#FFFFFF" fill-opacity="0.48" stroke="url(#cgRim)" stroke-width="1.3"/>',
        f'<text x="34" y="42" class="s" font-size="24" fill="{GRAPHITE}">Contribution graph</text>',
        f'<text x="34" y="60" class="m" font-size="9.8" fill="{MUTED}">ROLLING 12 MONTHS · {year} YTD: {year_total:,}</text>',
        f'<text x="866" y="44" text-anchor="end" class="s" font-size="24" fill="{VIOLET}">{recent_total:,}</text>',
        f'<text x="866" y="60" text-anchor="end" class="m" font-size="9.8" fill="{MUTED}">contributions (last 12 mo)</text>',
        f'<line x1="34" y1="73" x2="866" y2="73" stroke="{RULE}" stroke-width="1"/>',
    ]
    parsed = sorted([(date.fromisoformat(x["date"]), int(x.get("count", 0))) for x in days if "date" in x])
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
            color = EMPTY_CELL if count == 0 else "#A5F3FC" if count <= 2 else "#22D3EE" if count <= 5 else VIOLET if count <= 15 else VIOLET_DEEP
            out.append(f'<rect x="{ox+col*step}" y="{oy+row*step}" width="{cell}" height="{cell}" rx="2.5" fill="{color}"/>')
        lx = 708
        out.append(f'<text x="{lx-10}" y="232" text-anchor="end" class="m" font-size="10" fill="{MUTED}">Less</text>')
        for i, sw in enumerate([EMPTY_CELL, "#A5F3FC", "#22D3EE", VIOLET, VIOLET_DEEP]):
            out.append(f'<rect x="{lx+i*16}" y="221" width="12" height="12" rx="2.5" fill="{sw}"/>')
        out.append(f'<text x="{lx+84}" y="232" class="m" font-size="10" fill="{MUTED}">More</text>')
    out += [sample_badge(contrib.get("sample")), "</svg>"]
    return "".join(out)


def render_monthly(contrib, fonts):
    months = (contrib.get("months") or [])[-12:]
    if len(months) < 12:
        months = [{"month": "—", "count": 0}] * (12 - len(months)) + months
    vals = [int(m.get("count", 0)) for m in months]
    mx = max(vals + [1])
    best = max(vals) if vals else 0
    bi = vals.index(best) if best > 0 else -1
    b = contrib.get("busiest_day") or {}
    out = [
        svg_open(900, 328, fonts, title=f"Monthly activity: {sum(vals)} events, busiest {b.get('date','—')} ({b.get('count',0)})", font_keys=("serif", "mono")),
        f'<defs>{pearl_defs("mo")}<linearGradient id="moPeak" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="{VIOLET}"/><stop offset="100%" stop-color="{CYAN}"/></linearGradient></defs>',
        '<rect width="900" height="328" rx="20" fill="url(#moBg)"/>',
        '<rect x="1" y="1" width="898" height="326" rx="19" fill="#FFFFFF" fill-opacity="0.48" stroke="url(#moRim)" stroke-width="1.3"/>',
        f'<text x="34" y="42" class="s" font-size="24" fill="{GRAPHITE}">Monthly activity</text>',
        f'<text x="34" y="60" class="m" font-size="9.8" fill="{MUTED}">STREAK, ACTIVE DAYS &amp; BUSIEST DATE</text>',
        f'<line x1="34" y1="73" x2="866" y2="73" stroke="{RULE}" stroke-width="1"/>',
    ]
    base_y, max_h = 258, 146
    for frac in (0.25, 0.5, 0.75, 1.0):
        gy = base_y - max_h * frac
        out.append(f'<line x1="40" y1="{gy:.1f}" x2="678" y2="{gy:.1f}" stroke="{EMPTY_CELL}" stroke-width="1" stroke-dasharray="3,4"/>')
    out.append(f'<line x1="40" y1="{base_y}" x2="678" y2="{base_y}" stroke="{GRAPHITE}" stroke-width="1.2"/>')
    for i, m in enumerate(months):
        v = int(m.get("count", 0))
        x = 50 + i * 52
        h = max(3, max_h * v / mx) if v > 0 else 3
        y = base_y - h
        fill = "url(#moPeak)" if (i == bi and best > 0) else (GRAPHITE if v > 0 else "#DFDCEA")
        out.append(f'<rect x="{x}" y="{y:.1f}" width="32" height="{h:.1f}" rx="5" fill="{fill}"/>')
        out.append(f'<text x="{x+16}" y="278" text-anchor="middle" class="m" font-size="10" fill="{MUTED}">{esc(str(m.get("month",""))[-3:])}</text>')
        if v > 0:
            out.append(f'<text x="{x+16}" y="{max(92, y-7):.1f}" text-anchor="middle" class="m" font-size="{"12.5" if i==bi else "10"}" fill="{VIOLET if i==bi else MUTED}">{v}</text>')
    out.append(f'<line x1="706" y1="88" x2="706" y2="296" stroke="{RULE}" stroke-width="1"/>')
    for i, (lbl, val, unit, col) in enumerate([
        ("12-MO TOTAL", sum(vals), "events", VIOLET),
        ("ACTIVE DAYS", int(contrib.get("active_days", 0)), "days", GRAPHITE),
        ("LONGEST STREAK", int(contrib.get("longest_streak", 0)), "days", GRAPHITE),
        ("CURRENT STREAK", int(contrib.get("current_streak", 0)), "days", CYAN),
    ]):
        my = 104 + i * 45
        out += [f'<text x="728" y="{my}" class="m" font-size="9.5" fill="{MUTED}">{lbl}</text>', f'<text x="728" y="{my+22}" class="s" font-size="21" fill="{col}">{val:,}</text>', f'<text x="794" y="{my+21}" class="m" font-size="10" fill="{MUTED}">{unit}</text>']
    out += [
        f'<line x1="728" y1="278" x2="862" y2="278" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="728" y="294" class="m" font-size="9.5" fill="{MUTED}">BUSIEST DAY</text>',
        f'<text x="728" y="311" class="m" font-size="11.5" fill="{GRAPHITE}">{esc(b.get("date","—"))} · {b.get("count",0)}</text>',
        sample_badge(contrib.get("sample")), "</svg>",
    ]
    return "".join(out)


def render_footer_web(contrib, fonts):
    """Original animated spider-web-inspired network footer (elegant, technological, NOT scary)."""
    cx, cy = 450, 118
    nodes = [
        ("Python", 150, 62, CYAN_LIGHT),
        ("SQL", 275, 42, "#A78BFA"),
        ("Pandas", 625, 42, "#67E8F9"),
        ("Power BI", 750, 62, "#F3C84B"),
        ("AI Tools", 120, 128, "#C4B5FD"),
        ("Projects", 780, 128, "#67E8F9"),
        ("Web", 240, 186, "#38BDF8"),
        ("GitHub", 450, 198, "#F4F1EA"),
        ("LinkedIn", 660, 186, "#A78BFA"),
    ]
    out = [
        svg_open(900, 236, fonts, title="Gajanan Raje — Connected network footer linking skills, projects, and profiles", font_keys=("serif", "mono")),
        '<defs><linearGradient id="webBg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0%" stop-color="{SKY_DARK}"/><stop offset="55%" stop-color="{SKY_MID}"/><stop offset="100%" stop-color="#0D2236"/></linearGradient>'
        '<radialGradient id="webGlow" cx="50%" cy="50%" r="48%">'
        f'<stop offset="0%" stop-color="{VIOLET}" stop-opacity="0.24"/><stop offset="100%" stop-color="{CYAN}" stop-opacity="0"/></radialGradient></defs>',
        '<rect width="900" height="236" rx="20" fill="url(#webBg)"/>',
        '<rect width="900" height="236" rx="20" fill="url(#webGlow)"/>',
        '<rect x="1" y="1" width="898" height="234" rx="19" fill="none" stroke="#FFFFFF" stroke-opacity="0.16" stroke-width="1.2"/>',
    ]
    # Concentric delicate web rings
    for r, op in [(56, 0.24), (112, 0.16), (178, 0.11)]:
        out.append(f'<ellipse cx="{cx}" cy="{cy}" rx="{r*1.9:.0f}" ry="{r*0.56:.0f}" fill="none" stroke="{CYAN_LIGHT}" stroke-opacity="{op}" stroke-width="1"/>')
    # Radial web spokes + animated light particles
    for idx, (lbl, nx, ny, col) in enumerate(nodes):
        out.append(f'<path id="wb{idx}" d="M{cx},{cy} Q{(cx+nx)/2},{(cy+ny)/2-14} {nx},{ny}" fill="none" stroke="{col}" stroke-opacity="0.34" stroke-width="1.2"/>')
        if not STATIC:
            out.append(
                f'<circle r="2.6" fill="{col}"><animateMotion dur="{2.6+(idx%3)*0.7:.1f}s" repeatCount="indefinite" begin="{idx*0.28:.2f}s">'
                f'<mpath href="#wb{idx}"/></animateMotion></circle>'
            )
    # Cross-strands between neighboring outer nodes
    for a, b in [(0, 1), (1, 2), (2, 3), (4, 6), (6, 7), (7, 8), (8, 5), (0, 4), (3, 5)]:
        _, x1, y1, _ = nodes[a]
        _, x2, y2, _ = nodes[b]
        out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#A78BFA" stroke-opacity="0.2" stroke-width="1"/>')
    # Outer nodes
    for lbl, nx, ny, col in nodes:
        out += [
            f'<circle cx="{nx}" cy="{ny}" r="11" fill="{col}" fill-opacity="0.14" stroke="{col}" stroke-opacity="0.55" stroke-width="1"/>',
            f'<circle cx="{nx}" cy="{ny}" r="3.5" fill="{col}"/>',
            f'<text x="{nx}" y="{ny+23}" text-anchor="middle" class="m" font-size="9.5" fill="#E6E9FF">{esc(lbl)}</text>',
        ]
    # Central hub pill
    out += [
        f'<rect x="{cx-86}" y="{cy-21}" width="172" height="42" rx="21" fill="#0F1426" fill-opacity="0.92" stroke="{VIOLET}" stroke-opacity="0.7" stroke-width="1.3"/>',
        f'<text x="{cx}" y="{cy+5}" text-anchor="middle" class="s" font-size="16" fill="#F4F1EA">Gajanan Raje</text>',
        f'<text x="30" y="216" class="m" font-size="8.8" fill="#8E96B0">AURA · CONNECTED NETWORK</text>',
        f'<text x="870" y="216" text-anchor="end" class="m" font-size="8.8" fill="#8E96B0">© {contrib.get("year", date.today().year)}</text>',
        "</svg>",
    ]
    return "".join(out)


def render_divider():
    return "".join([
        svg_open(900, 20, fonts=None, decorative=True, font_keys=()),
        f'<defs><linearGradient id="dl" x1="0" y1="0" x2="1" y2="0"><stop offset="0%" stop-color="{VIOLET}" stop-opacity="0"/><stop offset="50%" stop-color="{CYAN}" stop-opacity="0.7"/><stop offset="100%" stop-color="{VIOLET}" stop-opacity="0"/></linearGradient></defs>',
        '<line x1="16" y1="10" x2="884" y2="10" stroke="url(#dl)" stroke-width="1.2"/>',
        f'<circle cx="450" cy="10" r="2.8" fill="{VIOLET}"/>',
        "</svg>",
    ])


def validate_svg(path, content):
    root = ET.parse(path).getroot()
    if re.search(r"<\s*script\b", content, re.I):
        raise RuntimeError(f"Script element in {path}")
    for elem in root.iter():
        for k, v in elem.attrib.items():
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
    body = "\n".join(f'<a href="{esc(p["url"])}"><img src="cards/repo-{i}.svg" width="49%" alt="{esc(p["name"])} repository card"/></a>' for i, p in enumerate(pins, 1)) if pins else "<p>No public pinned repositories found.</p>"
    rp.write_text(re.sub(re.escape(s) + r".*?" + re.escape(e), f"{s}\n{body}\n{e}", c, flags=re.S), encoding="utf-8")


def main():
    CARDS_DIR.mkdir(exist_ok=True)
    DATA_DIR.mkdir(exist_ok=True)
    contrib = load_json(DATA_DIR / "contributions.json", {"sample": True})
    repos = load_json(DATA_DIR / "repos.json", {"sample": True, "pinned": []})
    is_sample = bool(contrib.get("sample", True) or repos.get("sample", True))
    contrib["sample"] = repos["sample"] = is_sample

    fonts = load_fonts()
    specs = [
        ("hero.svg", render_hero(contrib, fonts)),
        ("mod-analyze.svg", render_module("an", "ANALYZE", "SQL, Pandas & EDA", VIOLET, fonts)),
        ("mod-ai.svg", render_module("ai", "EXPLORE AI", "Applied AI Workflows", CYAN, fonts)),
        ("mod-build.svg", render_module("bd", "BUILD", "Python Tools & Web", GRAPHITE, fonts)),
        ("mod-visualize.svg", render_module("vz", "VISUALIZE", "Power BI & Charts", "#7C3AED", fonts)),
        ("skills-iso.svg", render_skills_iso(fonts)),
        ("ai-tools.svg", render_ai_tools(fonts)),
        ("workflow.svg", render_workflow(fonts)),
        ("developer-city.svg", render_city(fonts)),
        ("snake.svg", render_snake(contrib, fonts)),
        ("contributions.svg", render_contributions(contrib, fonts)),
        ("monthly.svg", render_monthly(contrib, fonts)),
        ("footer-web.svg", render_footer_web(contrib, fonts)),
        ("divider.svg", render_divider()),
    ]
    pins = (repos.get("pinned") or [])[:6]
    for i, r in enumerate(pins, 1):
        specs.append((f"repo-{i}.svg", render_repo(r, i, fonts, sample=is_sample)))

    for fn, content in specs:
        targets = [(PREVIEW_DIR / "cards" / fn, content)] if STATIC else [(CARDS_DIR / fn, content), (PREVIEW_DIR / "cards" / fn, content)]
        for path, txt in targets:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(txt, encoding="utf-8")
            validate_svg(path, txt)

    if not STATIC:
        update_readme_repo_block(pins)

    # Preview HTML matching all 11 sections
    page = [
        '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        "<title>Gajanan Raje — AURA v2 Preview</title>"
        "<style>body{background:#E5E2EF;margin:20px;font-family:sans-serif}.stack{max-width:900px;margin:auto;display:flex;flex-direction:column;gap:16px}"
        ".mods{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.repos{display:grid;grid-template-columns:1fr 1fr;gap:12px}"
        "img{max-width:100%;height:auto;display:block;width:100%}@media(max-width:640px){.mods,.repos{grid-template-columns:1fr}}</style>"
        '<main class="stack">'
        '<img src="cards/hero.svg" alt="Hero">'
        '<section class="mods">'
        '<img src="cards/mod-analyze.svg" alt="ANALYZE"><img src="cards/mod-ai.svg" alt="EXPLORE AI">'
        '<img src="cards/mod-build.svg" alt="BUILD"><img src="cards/mod-visualize.svg" alt="VISUALIZE">'
        '</section>'
        '<img src="cards/skills-iso.svg" alt="Skills">'
        '<img src="cards/ai-tools.svg" alt="AI Tools">'
        '<section class="repos">'
        + "".join(f'<img src="cards/repo-{i}.svg" alt="{esc(p["name"])}">' for i, p in enumerate(pins, 1))
        + '</section>'
        '<img src="cards/workflow.svg" alt="Workflow">'
        '<img src="cards/developer-city.svg" alt="Developer City">'
        '<img src="cards/snake.svg" alt="Contribution Snake">'
        '<img src="cards/contributions.svg" alt="Contributions">'
        '<img src="cards/monthly.svg" alt="Monthly">'
        '<img src="cards/footer-web.svg" alt="Connected Network Footer">'
        '</main>'
    ]
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    (PREVIEW_DIR / "index.html").write_text("".join(page), encoding="utf-8")
    print(f"Validated {len(specs)} SVG cards as XML. sample={is_sample} static={STATIC}")

    if os.getenv("SKIP_BROWSER") != "1":
        try:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as p:
                browser = p.chromium.launch()
                shots = PREVIEW_DIR / "screenshots"
                shots.mkdir(exist_ok=True)
                pg = browser.new_page(viewport={"width": 1000, "height": 3400})
                pg.goto((PREVIEW_DIR / "index.html").resolve().as_uri())
                pg.wait_for_timeout(1600)
                pg.screenshot(path=str(shots / "animated-5s.png"), full_page=True)
                rm = browser.new_page(viewport={"width": 1000, "height": 3400}, reduced_motion="reduce")
                rm.goto((PREVIEW_DIR / "index.html").resolve().as_uri())
                rm.wait_for_timeout(400)
                rm.screenshot(path=str(shots / "reduced-motion.png"), full_page=True)
                mob = browser.new_page(viewport={"width": 390, "height": 1400})
                mob.goto((PREVIEW_DIR / "index.html").resolve().as_uri())
                mob.wait_for_timeout(500)
                mob.screenshot(path=str(shots / "mobile.png"), full_page=True)
                browser.close()
                print("Captured desktop, reduced-motion, and mobile Playwright screenshots.")
        except ImportError:
            if os.getenv("REQUIRE_BROWSER") == "1":
                raise RuntimeError("Playwright missing")


if __name__ == "__main__":
    main()
