# Optional Portrait Asset

The `scripts/render_readme_cards.py` script optionally reads `assets/portrait.txt` (up to 12 lines) to render a custom terminal ASCII portrait / prompt history inside the `hero.svg` profile card.

If `assets/portrait.txt` is missing, the script gracefully falls back to default built-in terminal lines:
```
$ whoami
gajanan-raje
$ focus --now
AI / DATA ANALYTICS
$ tools
python  pandas  sql
power-bi  web
$ status
building & learning
```

To customize your terminal view in `hero.svg`, create `assets/portrait.txt` with your desired lines.
