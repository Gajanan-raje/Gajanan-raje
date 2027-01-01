#!/usr/bin/env python3
"""Render Editorial Paper & Ink animated SVG profile cards for GitHub README.

Reads live metrics from data/contributions.json and data/repos.json.
Produces GitHub-safe SVGs (no <script>, no external hrefs, reduced-motion support).
All essential data is visible immediately at frame 0 — animations are strictly
decorative and never hide content even when embedded in <img> tags.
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

# Editorial Paper & Ink palette
PAPER = "#F5F1E8"
PAPER_ALT = "#EFEAE0"
INK = "#15130F"
MUTED = "#6D685E"
RULE = "#D8D1C4"
EMPTY_CELL = "#E4DED2"
BLUE = "#1F4BFF"
RED = "#E5483B"
YELLOW = "#F4C430"
GREEN = "#62B56A"

STATIC = os.getenv("STATIC") == "1"


def esc(value):
    return html.escape(str(value), quote=True)


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return default


def wrap_text(text, max_chars, max_lines=2):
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


def wrap_repo_name(name, max_chars=24, max_lines=2):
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
            "@keyframes shine{0%,62%{transform:translateX(-160%)}88%,100%{transform:translateX(220%)}}",
            "@keyframes pulse{0%{opacity:.7;transform:scale(1)}100%{opacity:0;transform:scale(2.05)}}",
            "@keyframes blink{0%,48%{opacity:1}50%,100%{opacity:0}}",
            "@keyframes nudge{0%,78%,100%{transform:translateX(0)}86%{transform:translateX(4px)}92%{transform:translateX(0)}}",
            "@keyframes breathe{0%,100%{opacity:1}50%{opacity:.65}}",
            "@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}",
        ]
    return "".join(rules)


def svg_open(w, h, fonts=None, bg=PAPER, radius=0, title=None, decorative=False, font_keys=("serif", "sans", "mono")):
    rx = f' rx="{radius}"' if radius else ""
    if decorative:
        a11y = ' aria-hidden="true"'
        title_el = ""
    else:
        a11y = ' role="img" aria-labelledby="svg-title"'
        title_el = f"<title id=\"svg-title\">{esc(title or 'Profile card')}</title>"
    style_el = ""
    if font_keys and fonts:
        style_el = f"<style><![CDATA[{style_block(fonts, font_keys)}]]></style>"
    elif not STATIC and font_keys == ():
        # Minimal style only for decorative SVGs when animated (none needed here)
        style_el = ""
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
        f'<rect x="{x}" y="{y}" width="128" height="22" rx="11" fill="{RED}"/>'
        f'<text x="{x + 64}" y="{y + 15}" text-anchor="middle" class="m" font-size="10" fill="{PAPER}">SAMPLE DATA</text>'
    )


def get_recent_total(contrib):
    recent = contrib.get("recent_days") or []
    if recent:
        return sum(int(x.get("count", 0)) for x in recent)
    return int(contrib.get("year_total", 0))


def render_hero(contrib, repos, fonts):
    year = contrib.get("year", date.today().year)
    recent_total = get_recent_total(contrib)
    pub_repos = int(repos.get("public_repos", 0))
    title = f"Gajanan Raje — TYBCA Student, Data Analytics & Web Development ({pub_repos} public repos, {recent_total} contributions in last 12 months)"
    dot_anim = "" if STATIC else ' style="animation:breathe 2.8s ease-in-out infinite"'
    out = [
        svg_open(900, 368, fonts, title=title, font_keys=("serif", "sans", "mono")),
        f'<rect x="1" y="1" width="898" height="366" rx="14" fill="{PAPER}" stroke="{RULE}" stroke-width="1.5"/>',
        f'<rect x="1" y="1" width="600" height="5" rx="2" fill="{INK}"/>',
        f'<rect x="601" y="1" width="120" height="5" fill="{BLUE}"/>',
        f'<rect x="721" y="1" width="90" height="5" fill="{RED}"/>',
        f'<rect x="811" y="1" width="88" height="5" rx="2" fill="{YELLOW}"/>',
        f'<line x1="42" y1="60" x2="508" y2="60" stroke="{RULE}" stroke-width="1"/>',
        f'<circle cx="48" cy="40" r="4" fill="{BLUE}"{dot_anim}/>',
        f'<text x="60" y="44" class="m" font-size="11" fill="{MUTED}">ISSUE 01 / {year}  ·  NANDED, MAHARASHTRA</text>',
        f'<text x="40" y="138" class="s" font-size="70" fill="{INK}">Gajanan</text>',
        f'<text x="40" y="210" class="s" font-size="70" fill="{BLUE}">Raje</text>',
    ]
    if not STATIC:
        out.append(
            '<defs><clipPath id="rajeClip"><rect x="38" y="148" width="230" height="78"/></clipPath></defs>'
            '<g clip-path="url(#rajeClip)">'
            '<rect x="38" y="148" width="90" height="78" fill="#FFFFFF" opacity="0.32" '
            'transform="skewX(-18)" style="animation:shine 5.5s ease-in-out infinite"/>'
            '</g>'
        )
    out += [
        f'<rect x="44" y="226" width="88" height="4" rx="2" fill="{RED}"/>',
        f'<rect x="138" y="226" width="32" height="4" rx="2" fill="{YELLOW}"/>',
        f'<text x="44" y="262" class="b" font-size="18" fill="{INK}">TYBCA Student  ·  Data Analytics &amp; Web Dev</text>',
        f'<text x="44" y="286" class="m" font-size="11.5" fill="{MUTED}">MGM&#x27;s College of Computer Science &amp; IT, Nanded</text>',
    ]
    x = 44
    for label, color in [("Python", BLUE), ("SQL", INK), ("Pandas", BLUE), ("Power BI", RED), ("Excel", INK)]:
        w = max(58, len(label) * 8 + 24)
        out.append(
            f'<rect x="{x}" y="308" width="{w}" height="28" rx="14" fill="{PAPER_ALT}" stroke="{color}" stroke-width="1.2"/>'
            f'<text x="{x + w / 2:.1f}" y="326" text-anchor="middle" class="m" font-size="11" fill="{color}">{esc(label)}</text>'
        )
        x += w + 8

    out += [
        f'<rect x="536" y="34" width="326" height="300" rx="12" fill="{INK}"/>',
        '<rect x="536" y="34" width="326" height="38" rx="12" fill="#1F1C16"/>',
        '<rect x="536" y="60" width="326" height="12" fill="#1F1C16"/>',
        f'<circle cx="558" cy="53" r="5" fill="{RED}"/>',
        f'<circle cx="576" cy="53" r="5" fill="{YELLOW}"/>',
        f'<circle cx="594" cy="53" r="5" fill="{GREEN}"/>',
        '<text x="616" y="57" class="m" font-size="10.5" fill="#B7B1A6">gajanan@portfolio:~</text>',
    ]
    lines = [
        ("$ whoami", YELLOW),
        ("Gajanan Harinarayan Raje", PAPER),
        ("$ focus --primary", YELLOW),
        ("Data Analytics / BI / Web", "#9FB4FF"),
        ("$ stack --core", YELLOW),
        ("Python · SQL · Pandas · NumPy", PAPER),
        ("Power BI · Excel · HTML/CSS/JS", PAPER),
        ("$ status --live", YELLOW),
        (f"{pub_repos} public repos · {recent_total} contribs/12m", GREEN),
    ]
    # All terminal lines are immediately visible; only the cursor blinks.
    for i, (text, color) in enumerate(lines):
        out.append(f'<text x="558" y="{104 + i * 24}" class="m" font-size="12" fill="{color}">{esc(text)}</text>')
    cursor_style = "" if STATIC else ' style="animation:blink 1.1s steps(1) infinite"'
    out += [
        f'<text x="558" y="320" class="m" font-size="12" fill="{YELLOW}">$</text>'
        f'<rect x="572" y="309" width="8" height="14" rx="1" fill="{PAPER}"{cursor_style}/>',
        sample_badge(contrib.get("sample"), x=734, y=14),
        "</svg>",
    ]
    return "".join(out)


def render_contributions(contrib, fonts):
    """Render rolling 52-week heatmap from recent_days (falls back to year_days)."""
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
        f'<rect x="1" y="1" width="898" height="266" rx="14" fill="{PAPER}" stroke="{RULE}" stroke-width="1.5"/>',
        f'<text x="34" y="42" class="s" font-size="27" fill="{INK}">Contribution graph</text>',
        f'<text x="34" y="61" class="m" font-size="10.5" fill="{MUTED}">'
        + (f"ROLLING 12 MONTHS  ·  {year} YTD: {year_total:,}" if is_rolling else f"CALENDAR YEAR {year}")
        + "</text>",
        f'<text x="866" y="44" text-anchor="end" class="s" font-size="24" fill="{BLUE}">{recent_total:,}</text>',
        f'<text x="866" y="61" text-anchor="end" class="m" font-size="10.5" fill="{MUTED}">'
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

        # All cells rendered at full opacity immediately for <img> & reduced-motion safety.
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
                color = "#C3D0FF"
            elif count <= 5:
                color = "#7B96FF"
            elif count <= 15:
                color = BLUE
            else:
                color = "#0D2BA8"
            out.append(f'<rect x="{cx}" y="{cy}" width="{cell_size}" height="{cell_size}" rx="2.5" fill="{color}"/>')

        range_label = f"{parsed[0][0].strftime('%b %d, %Y')}  →  {parsed[-1][0].strftime('%b %d, %Y')}"
        out.append(f'<text x="64" y="238" class="m" font-size="10" fill="{MUTED}">{esc(range_label)}</text>')
        lx = 708
        out.append(f'<text x="{lx - 10}" y="238" text-anchor="end" class="m" font-size="10" fill="{MUTED}">Less</text>')
        for i, swatch in enumerate([EMPTY_CELL, "#C3D0FF", "#7B96FF", BLUE, "#0D2BA8"]):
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
        svg_open(900, 340, fonts, title=title, font_keys=("serif", "mono")),
        f'<rect x="1" y="1" width="898" height="338" rx="14" fill="{PAPER}" stroke="{RULE}" stroke-width="1.5"/>',
        f'<text x="34" y="42" class="s" font-size="27" fill="{INK}">Monthly activity</text>',
        f'<text x="34" y="61" class="m" font-size="10.5" fill="{MUTED}">LAST 12 MONTHS  ·  REAL GITHUB COMMITS &amp; EVENTS</text>',
        f'<line x1="34" y1="74" x2="866" y2="74" stroke="{RULE}" stroke-width="1"/>',
    ]

    base_y = 266
    max_h = 152
    for frac in (0.25, 0.5, 0.75, 1.0):
        gy = base_y - max_h * frac
        out.append(
            f'<line x1="40" y1="{gy:.1f}" x2="678" y2="{gy:.1f}" stroke="{EMPTY_CELL}" stroke-width="1" stroke-dasharray="3,4"/>'
        )
    out.append(f'<line x1="40" y1="{base_y}" x2="678" y2="{base_y}" stroke="{INK}" stroke-width="1.2"/>')

    for i, m in enumerate(months):
        v = int(m.get("count", 0))
        x = 50 + i * 52
        h = max(3, max_h * v / mx) if v > 0 else 3
        y = base_y - h
        color = BLUE if (i == best_idx and best > 0) else (INK if v > 0 else "#D8D1C4")
        out.append(
            f'<rect x="{x}" y="{y:.1f}" width="32" height="{h:.1f}" rx="4" fill="{color}"/>'
            f'<text x="{x + 16}" y="286" text-anchor="middle" class="m" font-size="10" fill="{MUTED}">{esc(str(m.get("month", ""))[-3:])}</text>'
        )
        if v > 0:
            label_color = BLUE if i == best_idx else MUTED
            label_size = 13 if i == best_idx else 10
            out.append(
                f'<text x="{x + 16}" y="{max(92, y - 7):.1f}" text-anchor="middle" class="m" font-size="{label_size}" fill="{label_color}">{v}</text>'
            )

    out.append(f'<line x1="706" y1="90" x2="706" y2="306" stroke="{RULE}" stroke-width="1"/>')

    metrics = [
        ("12-MO TOTAL", total_12m, "events", BLUE),
        ("ACTIVE DAYS", int(contrib.get("active_days", 0)), "days", INK),
        ("LONGEST STREAK", int(contrib.get("longest_streak", 0)), "days", INK),
        ("CURRENT STREAK", int(contrib.get("current_streak", 0)), "days", RED if contrib.get("current_streak", 0) else MUTED),
    ]
    for i, (label, val, unit, color) in enumerate(metrics):
        my = 108 + i * 48
        out += [
            f'<text x="728" y="{my}" class="m" font-size="9.5" fill="{MUTED}">{label}</text>',
            f'<text x="728" y="{my + 24}" class="s" font-size="22" fill="{color}">{val:,}</text>',
            f'<text x="794" y="{my + 23}" class="m" font-size="10.5" fill="{MUTED}">{unit}</text>',
        ]

    out += [
        f'<line x1="728" y1="286" x2="862" y2="286" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="728" y="303" class="m" font-size="9.5" fill="{MUTED}">BUSIEST DAY</text>',
        f'<text x="728" y="320" class="m" font-size="11.5" fill="{INK}">{esc(b_date)}  ·  {b_count}</text>',
        sample_badge(contrib.get("sample")),
        "</svg>",
    ]
    return "".join(out)


def render_tile(kind, value, subtitle, fonts, delay=0.2, sample=False):
    colors = {"BUILD": BLUE, "DATA": RED, "LEARN": YELLOW}
    label_colors = {"BUILD": BLUE, "DATA": RED, "LEARN": "#A67C00"}
    color = colors[kind]
    lcolor = label_colors[kind]
    cta = {"BUILD": "VIEW REPOS", "DATA": "ACTIVITY LOG", "LEARN": "EXPLORE WORK"}[kind]
    v = max(0, int(value))
    title = f"{kind}: {v:,} {subtitle.lower()}"

    out = [
        svg_open(300, 224, fonts, title=title, font_keys=("serif", "mono")),
        f'<defs><clipPath id="tileClip-{kind}"><rect x="1.5" y="1.5" width="297" height="221" rx="14"/></clipPath></defs>',
        f'<rect x="1.5" y="1.5" width="297" height="221" rx="14" fill="{PAPER}" stroke="{RULE}" stroke-width="1.5"/>',
        f'<g clip-path="url(#tileClip-{kind})">'
        f'<rect x="0" y="0" width="300" height="8" fill="{color}"/>'
        + ("" if STATIC else f'<rect width="120" height="224" fill="#FFFFFF" opacity="0.22" style="animation:shine 6s ease-in-out {delay:.2f}s infinite"/>')
        + "</g>",
        f'<circle cx="268" cy="36" r="10" fill="none" stroke="{color}" stroke-width="1.5"'
        + ("" if STATIC else ' style="transform-origin:268px 36px;animation:pulse 2.4s ease-out infinite"')
        + "/>",
        f'<circle cx="268" cy="36" r="4" fill="{color}"/>',
        f'<text x="24" y="42" class="m" font-size="12" fill="{lcolor}">{kind}</text>',
        f'<text x="24" y="68" class="m" font-size="10" fill="{MUTED}">{esc(subtitle)}</text>',
        f'<text x="24" y="140" class="s" font-size="50" fill="{INK}">{v:,}</text>',
        f'<line x1="24" y1="168" x2="276" y2="168" stroke="{RULE}" stroke-width="1"/>',
        f'<text x="24" y="196" class="m" font-size="11.5" fill="{INK}">{cta}</text>',
        f'<path d="M256 192h16m-5 -5l5 5 -5 5" stroke="{lcolor}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" fill="none"'
        + ("" if STATIC else ' style="animation:nudge 3.4s infinite"')
        + "/>",
        sample_badge(sample, x=156, y=14),
        "</svg>",
    ]
    return "".join(out)


def render_repo(repo_data, index, fonts, sample=False):
    accent_cycle = [BLUE, RED, YELLOW, INK, BLUE, RED]
    accent = accent_cycle[(index - 1) % len(accent_cycle)]
    accent_text = "#9E7700" if accent == YELLOW else accent

    name = repo_data.get("name", "Repository")
    desc = repo_data.get("description") or "No description provided on GitHub."
    lang = repo_data.get("language") or "Not specified"
    lang_color = repo_data.get("language_color") or BLUE
    stars = int(repo_data.get("stars", 0))
    title = f"Project {index:02d}: {name} — {lang}, {stars} stars"

    title_lines = wrap_repo_name(name, max_chars=26, max_lines=2)
    desc_lines = wrap_text(desc, max_chars=52, max_lines=3)

    out = [
        svg_open(440, 224, fonts, title=title, font_keys=("serif", "sans", "mono")),
        f'<rect x="1" y="1" width="438" height="222" rx="12" fill="{PAPER}" stroke="{RULE}" stroke-width="1.5"/>',
        f'<rect x="1" y="1" width="7" height="222" rx="3" fill="{accent}"/>',
        f'<text x="26" y="30" class="m" font-size="10" fill="{accent_text}">PROJECT / {index:02d}</text>',
        f'<line x1="26" y1="40" x2="416" y2="40" stroke="{EMPTY_CELL}" stroke-width="1"/>',
    ]

    for j, line in enumerate(title_lines):
        out.append(f'<text x="26" y="{70 + j * 24}" class="s" font-size="19.5" fill="{INK}">{esc(line)}</text>')

    desc_start_y = 70 + len(title_lines) * 24 + 8
    for j, line in enumerate(desc_lines):
        out.append(f'<text x="26" y="{desc_start_y + j * 17}" class="b" font-size="12" fill="{MUTED}">{esc(line)}</text>')

    out += [
        f'<line x1="26" y1="176" x2="416" y2="176" stroke="{RULE}" stroke-width="1"/>',
        f'<circle cx="32" cy="197" r="5" fill="{esc(lang_color)}"/>',
        f'<text x="45" y="201" class="m" font-size="11" fill="{INK}">{esc(lang)}</text>',
        f'<text x="382" y="201" text-anchor="end" class="m" font-size="11" fill="{MUTED}">★ {stars}</text>',
        f'<path d="M398 197h14m-4 -4l4 4 -4 4" stroke="{accent_text}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" fill="none"/>',
        sample_badge(sample, x=290, y=12),
        "</svg>",
    ]
    return "".join(out)


def render_divider():
    """Purely decorative divider — zero embedded fonts (< 1 KB)."""
    return "".join([
        svg_open(900, 28, fonts=None, bg=PAPER, decorative=True, font_keys=()),
        f'<line x1="12" y1="14" x2="414" y2="14" stroke="{RULE}" stroke-width="1.5"/>',
        f'<circle cx="432" cy="14" r="3.5" fill="{BLUE}"/>',
        f'<circle cx="450" cy="14" r="3.5" fill="{RED}"/>',
        f'<circle cx="468" cy="14" r="3.5" fill="{YELLOW}"/>',
        f'<line x1="486" y1="14" x2="888" y2="14" stroke="{RULE}" stroke-width="1.5"/>',
        "</svg>",
    ])


def render_footer(contrib, fonts):
    year = contrib.get("year", date.today().year)
    title = f"Gajanan Raje — Editorial Paper & Ink Portfolio, Nanded, Maharashtra, India ({year})"
    return "".join([
        svg_open(900, 124, fonts, bg=INK, radius=14, title=title, font_keys=("serif", "mono")),
        f'<rect x="0" y="116" width="540" height="8" rx="2" fill="{BLUE}"/>',
        f'<rect x="540" y="116" width="200" height="8" fill="{RED}"/>',
        f'<rect x="740" y="116" width="160" height="8" rx="2" fill="{YELLOW}"/>',
        f'<text x="40" y="54" class="s" font-size="26" fill="{PAPER}">Gajanan Raje</text>',
        '<text x="40" y="80" class="m" font-size="11" fill="#BDB7AA">Editorial Paper &amp; Ink Portfolio  ·  Nanded, Maharashtra, India</text>',
        f'<text x="860" y="52" text-anchor="end" class="m" font-size="11" fill="{YELLOW}">DATA · ANALYTICS · WEB</text>',
        f'<text x="860" y="80" text-anchor="end" class="m" font-size="10.5" fill="#9E988B">Build with curiosity. Analyze with clarity.  © {year}</text>',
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
        ("tile-build.svg", render_tile("BUILD", repos.get("public_repos", 0), "PUBLIC REPOSITORIES", fonts, delay=0.2, sample=is_sample)),
        ("tile-data.svg", render_tile("DATA", recent_total, "CONTRIBUTIONS (12 MO)", fonts, delay=1.1, sample=is_sample)),
        ("tile-learn.svg", render_tile("LEARN", contrib.get("active_days", 0), "ACTIVE DAYS (12 MO)", fonts, delay=2.0, sample=is_sample)),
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
        "<title>Gajanan Raje — Profile Preview</title>"
        "<style>body{background:#E9E3D6;margin:24px;font-family:sans-serif}.stack{max-width:900px;margin:auto;display:flex;flex-direction:column;gap:18px}"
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
                pg = browser.new_page(viewport={"width": 1000, "height": 2300})
                pg.goto((PREVIEW_DIR / "index.html").resolve().as_uri())
                shots = PREVIEW_DIR / "screenshots"
                shots.mkdir(exist_ok=True)
                pg.wait_for_timeout(1200)
                pg.screenshot(path=str(shots / "animated-1s.png"), full_page=True)
                pg.wait_for_timeout(3800)
                pg.screenshot(path=str(shots / "animated-5s.png"), full_page=True)
                rm = browser.new_page(viewport={"width": 1000, "height": 2300}, reduced_motion="reduce")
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
