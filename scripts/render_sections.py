#!/usr/bin/env python3
"""Draw the hand-written README sections (project cards and workflow diagram).

Run this after editing the text below. It needs only the Python standard library.
Every figure here comes from the linked project's own README.
"""
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "cards" / "sections"
PAPER, INK, BLUE, RED, YELLOW, GREY = "#F5F1E8", "#15130F", "#1F4BFF", "#E5483B", "#F4C430", "#5E5A52"
SERIF = "Georgia,'DejaVu Serif',serif"
MONO = "'DejaVu Sans Mono',Menlo,Consolas,monospace"
STYLE = (
    "<style>.r{animation:draw 1.2s ease-out both;transform-box:fill-box;transform-origin:left}"
    "@keyframes draw{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
    "@media (prefers-reduced-motion:reduce){.r{animation:none}}</style>"
)


def text(x, y, value, size=14, color=INK, font=MONO, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" '
            f'fill="{color}" text-anchor="{anchor}">{escape(value)}</text>')


def svg(width, height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img"><title>{escape(title)}</title>{STYLE}'
            f'<rect width="{width}" height="{height}" rx="10" fill="{PAPER}"/>{body}</svg>\n')


def project(accent, tag, title, figure, caption, tools):
    return svg(440, 210, f"{title}: {figure} {caption}",
               f'<rect class="r" x="24" y="20" width="70" height="5" fill="{accent}"/>'
               + text(24, 48, tag, 11, GREY) + text(24, 80, title, 22, INK, SERIF)
               + text(24, 132, figure, 40, BLUE, SERIF) + text(24, 156, caption, 12, GREY)
               + text(24, 188, tools, 11))


def pipeline():
    steps = [("01", "Question"), ("02", "Clean"), ("03", "Explore"), ("04", "Visualise"), ("05", "Recommend")]
    body = ""
    for i, (number, label) in enumerate(steps):
        x = 24 + i * 176
        body += (f'<rect x="{x}" y="24" width="148" height="82" rx="10" fill="none" stroke="{INK}" stroke-width="1.5"/>'
                 + text(x + 74, 52, number, 12, BLUE, anchor="middle")
                 + text(x + 74, 83, label, 17, INK, SERIF, "middle"))
        if i < len(steps) - 1:
            body += f'<path d="M{x + 152} 65h18m-6-5l6 5-6 5" fill="none" stroke="{BLUE}" stroke-width="2"/>'
    return svg(900, 130, "Workflow: question, clean, explore, visualise, recommend", body)


FILES = {
    "pipeline.svg": pipeline(),
    "superstore.svg": project(BLUE, "RETAIL ANALYTICS", "Superstore Sales", "9,994", "order lines, 2014 to 2017", "pandas · seaborn · Power BI"),
    "healthcare.svg": project(RED, "HEALTHCARE ANALYTICS", "Doctor Visits", "5,190", "patient records analysed", "pandas · matplotlib · seaborn"),
    "agriculture.svg": project(YELLOW, "AGRICULTURE ANALYTICS", "Seasonal Performance", "4,000", "farm records, three seasons", "pandas · seaborn · SciPy"),
    "supermarket.svg": project(INK, "SALES ANALYTICS", "Supermarket Sales", "500", "transactions analysed", "pandas · matplotlib · Jupyter"),
}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, content in FILES.items():
        (OUT / name).write_text(content, encoding="utf-8")
    print(f"Wrote {len(FILES)} files to {OUT}")
