// Draws every card (light + dark) into profile/cards/ and writes README.md
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..');
const cfg = JSON.parse(fs.readFileSync(path.join(here, 'config.json'), 'utf8'));

const optional = async (n) => { try { return await import(n); } catch { return null; } };
const sharp = (await optional('sharp'))?.default;
const si = await optional('simple-icons');
const subsetFont = (await optional('subset-font'))?.default;
if (!sharp) { console.error('sharp is required to read the photo. Run: npm install'); process.exit(1); }
if (!si) console.warn('simple-icons not found: using simple fallback icons.');
if (!subsetFont) console.warn('subset-font not found: cards will use the viewer\'s monospace font.');

const fontPath = [
  'fonts/JetBrainsMono-Bold.ttf',
  '../node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-700-normal.woff2',
  '../node_modules/@fontsource/jetbrains-mono/files/jetbrains-mono-latin-700-normal.woff',
].map((f) => path.join(here, f)).find((f) => fs.existsSync(f));
const fontBuf = fontPath ? fs.readFileSync(fontPath) : null;
if (!fontBuf) console.warn('JetBrains Mono not found: cards will use the viewer\'s monospace font.');

// ---------- data (real if fetched, otherwise labelled sample) ----------
const rng = (seed) => () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };

function sampleData() {
  const r = rng(7);
  const end = new Date(); end.setUTCHours(0, 0, 0, 0);
  const start = new Date(end); start.setUTCDate(start.getUTCDate() - 364); start.setUTCDate(start.getUTCDate() - start.getUTCDay());
  const calendar = [];
  for (const d = new Date(start); d <= end; d.setUTCDate(d.getUTCDate() + 1)) {
    const x = r();
    calendar.push({ date: d.toISOString().slice(0, 10), count: x < 0.45 ? 0 : Math.floor(r() * 9) + 1 });
  }
  for (let i = 120; i < 134; i++) calendar[i].count = Math.max(calendar[i].count, 2);
  return {
    stats: { commits: 120, prs: 8, issues: 3, stars: 5, repos: 15 },
    calendar,
    languages: [{ name: 'Jupyter Notebook', size: 62 }, { name: 'Python', size: 24 }, { name: 'SQL', size: 8 }, { name: 'Other', size: 6 }],
  };
}
const dataFile = path.join(here, 'data', 'github.json');
const real = fs.existsSync(dataFile);
const data = real ? JSON.parse(fs.readFileSync(dataFile, 'utf8')) : sampleData();
const SAMPLE = !real;
console.log(SAMPLE ? 'Using SAMPLE data (no profile/data/github.json).' : `Using real data fetched ${data.fetchedAt}.`);

// ---------- theme ----------
const THEME = {
  dark: { bg: '#080B14', panel: '#101827', border: '#1E2A44', text: '#F1F5F9', sub: '#94A3B8', acc: '#00E5FF', acc2: '#A855F7',
    scale: ['#141C2E', '#0F2F3E', '#0B4F63', '#0A7990', '#00A3BF', '#00C8E6', '#00E5FF'],
    langs: ['#00E5FF', '#A855F7', '#8B5CF6', '#38BDF8', '#2DD4BF', '#64748B'] },
  light: { bg: '#F8FAFC', panel: '#EEF2F7', border: '#CBD5E1', text: '#0F172A', sub: '#64748B', acc: '#0891B2', acc2: '#9333EA',
    scale: ['#E2E8F0', '#C9EEF5', '#9BE0EE', '#5CCBE0', '#1AA9C6', '#0B7B95', '#064E63'],
    langs: ['#0891B2', '#9333EA', '#7C3AED', '#0284C7', '#0D9488', '#64748B'] },
};

// ---------- helpers ----------
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const hash7 = (s) => { let h = 0x811c9dc5; for (const ch of s) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619) >>> 0; } return h.toString(16).padStart(8, '0').slice(0, 7); };
const wrap = (s, n) => { const out = []; let cur = ''; for (const w of s.split(' ')) { if ((cur + ' ' + w).trim().length > n) { out.push(cur); cur = w; } else cur = (cur + ' ' + w).trim(); } if (cur) out.push(cur); return out; };
const fmtDate = (iso) => new Date(iso + 'T00:00:00Z').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });

const FF = "'JB','JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace";
const BASE_CSS = `text{font-family:${FF};font-weight:700}
.p,.fl,.dp{transform-box:fill-box;transform-origin:center;animation-duration:12s;animation-iteration-count:infinite;animation-fill-mode:backwards;animation-timing-function:ease-out}
.p{animation-name:pop}.fl{animation-name:flip}.dp{animation-name:drop}
.dr{stroke-dasharray:1;animation:dr 12s infinite backwards}
.sw{animation:sw 12s infinite}
@keyframes pop{0%{opacity:0;transform:scale(.2)}5%{opacity:1;transform:scale(1.15)}7%,85%{opacity:1;transform:scale(1)}92%,100%{opacity:0;transform:scale(.2)}}
@keyframes flip{0%{opacity:0;transform:scaleX(0)}6%{opacity:1;transform:scaleX(1)}85%{opacity:1;transform:scaleX(1)}92%,100%{opacity:0;transform:scaleX(0)}}
@keyframes drop{0%{opacity:0;transform:translateY(-36px)}5%{opacity:1;transform:translateY(0)}85%{opacity:1;transform:translateY(0)}92%,100%{opacity:0;transform:translateY(-36px)}}
@keyframes dr{0%{stroke-dashoffset:1}25%,85%{stroke-dashoffset:0}92%,100%{stroke-dashoffset:1}}
@keyframes sw{0%,20%{transform:translateX(-160px)}45%,100%{transform:translateX(900px)}}
@media (prefers-reduced-motion:reduce){.p,.fl,.dp,.dr,.sw{animation:none!important}.sw{display:none}}`;

async function fontCss(chars) {
  if (!fontBuf || !subsetFont) return '';
  try {
    const out = await subsetFont(fontBuf, [...chars].join(''), { targetFormat: 'woff2' });
    return `@font-face{font-family:'JB';font-weight:700;src:url(data:font/woff2;base64,${Buffer.from(out).toString('base64')}) format('woff2')}`;
  } catch (e) { console.warn('font subset failed, using fallback font:', e.message); return ''; }
}

class Card {
  constructor(w, h, mode) { this.w = w; this.h = h; this.m = mode; this.T = THEME[mode]; this.parts = []; this.chars = new Set('0123456789 .,-'); this.add(`<rect x=".5" y=".5" width="${w - 1}" height="${h - 1}" rx="14" fill="${this.T.bg}" stroke="${this.T.border}"/>`); }
  add(s) { this.parts.push(s); }
  text(x, y, s, size, fill, extra = '') { for (const ch of String(s)) this.chars.add(ch); this.add(`<text x="${x}" y="${y}" font-size="${size}" fill="${fill}" ${extra}>${esc(s)}</text>`); }
  sq(x, y, s, fill, delay = 0, cls = 'p', rx = 2) { this.add(`<rect class="${cls}" x="${x}" y="${y}" width="${s}" height="${s}" rx="${rx}" fill="${fill}" style="animation-delay:${Math.round(delay)}ms"/>`); }
  label(s) { this.text(32, 40, s, 18, this.T.sub); if (SAMPLE && this.sampleLabel) this.text(this.w - 32, 40, 'Sample data', 18, this.T.sub, 'text-anchor="end"'); }
  async svg(title) {
    const css = await fontCss(this.chars);
    return `<svg xmlns="http://www.w3.org/2000/svg" width="${this.w}" height="${this.h}" viewBox="0 0 ${this.w} ${this.h}" role="img" aria-label="${esc(title)}"><title>${esc(title)}</title><style>${css}${BASE_CSS}</style>${this.parts.join('')}</svg>`;
  }
}

// ---------- 5x7 pixel font ----------
const G = {
  A: '.###./#...#/#...#/#####/#...#/#...#/#...#', B: '####./#...#/#...#/####./#...#/#...#/####.', C: '.###./#...#/#..../#..../#..../#...#/.###.',
  D: '####./#...#/#...#/#...#/#...#/#...#/####.', E: '#####/#..../#..../####./#..../#..../#####', F: '#####/#..../#..../####./#..../#..../#....',
  G: '.###./#...#/#..../#.###/#...#/#...#/.###.', H: '#...#/#...#/#...#/#####/#...#/#...#/#...#', I: '#####/..#../..#../..#../..#../..#../#####',
  J: '..###/...#./...#./...#./...#./#..#./.##..', K: '#...#/#..#./#.#../##.../#.#../#..#./#...#', L: '#..../#..../#..../#..../#..../#..../#####',
  M: '#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#', N: '#...#/##..#/#.#.#/#..##/#...#/#...#/#...#', O: '.###./#...#/#...#/#...#/#...#/#...#/.###.',
  P: '####./#...#/#...#/####./#..../#..../#....', Q: '.###./#...#/#...#/#...#/#.#.#/#..#./.##.#', R: '####./#...#/#...#/####./#.#../#..#./#...#',
  S: '.####/#..../#..../.###./....#/....#/####.', T: '#####/..#../..#../..#../..#../..#../..#..', U: '#...#/#...#/#...#/#...#/#...#/#...#/.###.',
  V: '#...#/#...#/#...#/#...#/#...#/.#.#./..#..', W: '#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#', X: '#...#/#...#/.#.#./..#../.#.#./#...#/#...#',
  Y: '#...#/#...#/.#.#./..#../..#../..#../..#..', Z: '#####/....#/...#./..#../.#.../#..../#####',
  ' ': '...../...../...../...../...../...../.....',
};

// ---------- photo -> 40x40 shade levels (0 = background) ----------
async function photoLevels() {
  const { file, crop } = cfg.photo;
  const img = sharp(path.join(here, file));
  const meta = await img.metadata();
  const size = Math.min(crop.size, meta.width, meta.height);
  const left = Math.min(crop.left, meta.width - size), top = Math.min(crop.top, meta.height - size);
  const { data: px } = await img.extract({ left, top, width: size, height: size }).resize(40, 40, { fit: 'fill' }).removeAlpha().raw().toBuffer({ resolveWithObject: true });
  const at = (x, y) => [px[(y * 40 + x) * 3], px[(y * 40 + x) * 3 + 1], px[(y * 40 + x) * 3 + 2]];
  const bg = [0, 0, 0]; let n = 0;
  for (const [x0, x1] of [[0, 3], [37, 40]]) for (let y = 0; y < 3; y++) for (let x = x0; x < x1; x++) { const c = at(x, y); bg[0] += c[0]; bg[1] += c[1]; bg[2] += c[2]; n++; }
  bg.forEach((_, i) => (bg[i] /= n));
  const lum = (c) => 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2];
  const fg = [], L = [];
  for (let i = 0; i < 1600; i++) {
    const c = at(i % 40, Math.floor(i / 40));
    const dist = Math.hypot(c[0] - bg[0], c[1] - bg[1], c[2] - bg[2]);
    if (dist > 32) { fg.push(i); L[i] = lum(c); }
  }
  const sorted = fg.map((i) => L[i]).sort((a, b) => a - b);
  const lo = sorted[Math.floor(sorted.length * 0.04)] ?? 0, hi = sorted[Math.floor(sorted.length * 0.96)] ?? 255;
  const norm = (v) => Math.min(1, Math.max(0, (v - lo) / Math.max(1, hi - lo)));
  const light = new Array(1600).fill(0), dark = new Array(1600).fill(0);
  for (const i of fg) { const v = norm(L[i]); light[i] = 1 + Math.round((1 - v) * 5); dark[i] = 1 + Math.round(v * 5); }
  return { light, dark };
}

// ---------- icons ----------
function icon(c, name, iconKey, x, y, size) {
  const def = si?.[iconKey];
  if (def?.path) { c.add(`<g transform="translate(${x} ${y}) scale(${size / 24})"><path d="${def.path}" fill="${c.T.acc}"/></g>`); return; }
  const ini = name.replace(/[^A-Za-z]/g, '').slice(0, 2).toUpperCase();
  c.add(`<rect x="${x + 2}" y="${y + 2}" width="${size - 4}" height="${size - 4}" rx="8" fill="none" stroke="${c.T.acc}" stroke-width="3"/>`);
  c.text(x + size / 2, y + size / 2 + size * 0.14, ini, size * 0.4, c.T.acc, 'text-anchor="middle"');
}

// ---------- cards ----------
let LEVELS;
function header(m) {
  const c = new Card(1280, 420, m), T = c.T, lv = LEVELS[m];
  const cell = 8, pitch = 9, ox = 40, oy = 30;
  for (let y = 0; y < 40; y++) for (let x = 0; x < 40; x++) c.sq(ox + x * pitch, oy + y * pitch, cell, T.scale[lv[y * 40 + x]], (x + y) * 18);
  const name = cfg.name.toUpperCase().slice(0, 8);
  const nameCols = name.length * 6 - 1;
  const pitchN = Math.min(19, Math.floor(800 / (nameCols + 2)));
  const totalCols = Math.floor(800 / pitchN), rows = 11, startCol = Math.floor((totalCols - nameCols) / 2), startRow = 2;
  const gx = 440, gy = 40, cs = pitchN - 3, r = rng(11);
  const lit = new Set();
  [...name].forEach((ch, li) => (G[ch] ?? G[' ']).split('/').forEach((row, ry) => [...row].forEach((v, rx) => { if (v === '#') lit.add(`${startCol + li * 6 + rx},${startRow + ry}`); })));
  for (let ry = 0; ry < rows; ry++) for (let cx = 0; cx < totalCols; cx++) {
    const q = r(); const lvl = q < 0.5 ? 0 : q < 0.75 ? 1 : q < 0.9 ? 2 : 3;
    c.sq(gx + cx * pitchN, gy + ry * pitchN, cs, T.scale[lvl], (cx + ry) * 16);
  }
  for (const k of lit) { const [cx, ry] = k.split(',').map(Number); c.sq(gx + cx * pitchN, gy + ry * pitchN, cs, T.scale[6], 1400 + (cx - startCol) * 50); }
  const nx = gx + startCol * pitchN, nw = nameCols * pitchN, ny = gy + startRow * pitchN, nh = 7 * pitchN;
  c.add(`<defs><clipPath id="nc"><rect x="${nx}" y="${ny}" width="${nw}" height="${nh}"/></clipPath><linearGradient id="sg" x1="0" x2="1"><stop offset="0" stop-color="${T.text}" stop-opacity="0"/><stop offset=".5" stop-color="${T.text}" stop-opacity=".45"/><stop offset="1" stop-color="${T.text}" stop-opacity="0"/></linearGradient></defs>`);
  c.add(`<g clip-path="url(#nc)"><rect class="sw" x="${nx - 120}" y="${ny}" width="120" height="${nh}" fill="url(#sg)"/></g>`);
  c.add('<g class="p" style="animation-delay:3000ms">'); c.text(440, 318, cfg.role, 30, T.text); c.text(440, 360, cfg.location, 22, T.sub); c.add('</g>');
  return [c, `${cfg.name}: ${cfg.role}, ${cfg.location}`];
}

function about(m) {
  const items = cfg.about, h = 96 + (items.length - 1) * 64 + 40;
  const c = new Card(1280, h, m), T = c.T;
  c.label('$ git log --graph --oneline');
  const x0 = 56, y0 = 96, step = 64;
  c.add(`<path class="dr" pathLength="1" d="M${x0} ${y0}V${y0 + (items.length - 1) * step}" stroke="${T.acc2}" stroke-width="3" fill="none" style="animation-delay:200ms"/>`);
  items.forEach((it, i) => {
    const y = y0 + i * step, d = 300 + i * 450;
    c.add(`<circle class="p" cx="${x0}" cy="${y}" r="9" fill="${i === 0 ? T.acc : T.bg}" stroke="${i === 0 ? T.acc : T.acc2}" stroke-width="3" style="animation-delay:${d}ms"/>`);
    c.add(`<g class="p" style="animation-delay:${d}ms">`);
    c.text(96, y + 8, hash7(it.msg + it.date), 24, T.acc2);
    let mx = 96 + 7 * 14.4 + 20;
    if (i === 0) { c.text(mx, y + 8, '(HEAD -> main)', 24, T.acc); mx += 14 * 14.4 + 20; }
    c.text(mx, y + 8, it.msg, 24, T.text);
    c.text(1248, y + 8, it.date, 24, T.sub, 'text-anchor="end"');
    c.add('</g>');
  });
  return [c, 'Git log style timeline: ' + items.map((i) => i.msg).join('; ')];
}

function stack(m) {
  const items = cfg.stack, cols = 8, tile = 140, gap = 12;
  const rowsN = Math.ceil(items.length / cols), h = 64 + rowsN * (tile + gap) + 12;
  const c = new Card(1280, h, m), T = c.T;
  c.label('$ ls ./stack');
  const x0 = Math.round((1280 - (cols * tile + (cols - 1) * gap)) / 2);
  items.forEach((it, i) => {
    const x = x0 + (i % cols) * (tile + gap), y = 60 + Math.floor(i / cols) * (tile + gap), d = 200 + i * 120;
    c.add(`<g class="fl" style="animation-delay:${d}ms"><rect x="${x}" y="${y}" width="${tile}" height="${tile}" rx="12" fill="${T.panel}" stroke="${T.border}"/>`);
    icon(c, it.name, it.icon, x + tile / 2 - 28, y + 22, 56);
    c.text(x + tile / 2, y + 112, it.name, 20, T.text, 'text-anchor="middle"');
    c.add('</g>');
  });
  return [c, 'Tech stack: ' + items.map((i) => i.name).join(', ')];
}

function stats(m) {
  const c = new Card(630, 380, m), T = c.T; c.sampleLabel = true;
  c.label('$ git stats --year');
  const s = data.stats, cols = [['commits', s.commits], ['PRs', s.prs], ['issues', s.issues], ['stars', s.stars], ['repos', s.repos]];
  const base = 316, bh = 20, gap = 4;
  cols.forEach(([label, v], i) => {
    const cx = 95 + i * 110, n = v <= 0 ? 0 : Math.min(10, Math.max(1, Math.round((10 * Math.log10(v + 1)) / Math.log10(1001))));
    for (let j = 0; j < n; j++) c.add(`<rect class="dp" x="${cx - 35}" y="${base - (j + 1) * (bh + gap) + gap}" width="70" height="${bh}" rx="3" fill="${T.scale[Math.min(6, 2 + Math.floor((j * 5) / Math.max(n, 1)))]}" style="animation-delay:${i * 300 + j * 70}ms"/>`);
    c.text(cx, base - n * (bh + gap) - 4, v, 26, T.text, `text-anchor="middle" class="p" style="animation-delay:${i * 300 + n * 70}ms"`);
    c.text(cx, base + 30, label, 18, T.sub, 'text-anchor="middle"');
  });
  return [c, `GitHub statistics for the last 12 months: ${cols.map(([l, v]) => `${v} ${l}`).join(', ')}${SAMPLE ? ' (sample data)' : ''}`];
}

function languages(m) {
  const c = new Card(630, 380, m), T = c.T; c.sampleLabel = true;
  c.label('$ git languages');
  const total = data.languages.reduce((a, l) => a + l.size, 0) || 1;
  let list = data.languages.slice(0, 5); const rest = data.languages.slice(5).reduce((a, l) => a + l.size, 0);
  if (rest > 0) list = [...list, { name: 'Other', size: rest }];
  const raw = list.map((l) => (l.size / total) * 100), floor = raw.map(Math.floor);
  let left = 100 - floor.reduce((a, b) => a + b, 0);
  raw.map((v, i) => [v - Math.floor(v), i]).sort((a, b) => b[0] - a[0]).forEach(([, i]) => { if (left-- > 0) floor[i]++; });
  let k = 0;
  list.forEach((l, li) => { for (let q = 0; q < floor[li]; q++, k++) c.sq(36 + (k % 10) * 26, 70 + Math.floor(k / 10) * 26, 22, T.langs[li], k * 28); });
  list.forEach((l, li) => {
    const y = 96 + li * 42;
    c.add(`<g class="p" style="animation-delay:${600 + li * 150}ms"><rect x="330" y="${y - 14}" width="18" height="18" rx="3" fill="${T.langs[li]}"/>`);
    c.text(360, y + 2, l.name.length > 17 ? l.name.slice(0, 16) + '.' : l.name, 20, T.text); c.text(596, y + 2, floor[li] + '%', 20, T.sub, 'text-anchor="end"'); c.add('</g>');
  });
  return [c, 'Languages by code size: ' + list.map((l, i) => `${l.name} ${floor[i]}%`).join(', ') + (SAMPLE ? ' (sample data)' : '')];
}

function streakCard(m) {
  const c = new Card(1280, 330, m), T = c.T; c.sampleLabel = true;
  c.label('$ git streak --year');
  const days = data.calendar, startDow = new Date(days[0].date + 'T00:00:00Z').getUTCDay();
  const mx = Math.max(1, ...days.map((d) => d.count)), map = [0, 2, 3, 5, 6];
  let best = 0, bs = 0, run = 0, rs = 0;
  days.forEach((d, i) => { if (d.count > 0) { if (!run) rs = i; run++; if (run > best) { best = run; bs = rs; } } else run = 0; });
  let ce = days.length - 1; if (days[ce].count === 0) ce--;
  let cur = 0; for (let i = ce; i >= 0 && days[i].count > 0; i--) cur++;
  const total = days.reduce((a, d) => a + d.count, 0);
  const ox = 36, oy = 64, pitch = 18;
  days.forEach((d, i) => { const idx = i + startDow, col = Math.floor(idx / 7), row = idx % 7; const q = d.count === 0 ? 0 : Math.min(4, Math.ceil((d.count / mx) * 4)); c.sq(ox + col * pitch, oy + row * pitch, 15, T.scale[map[q]], col * 28 + row * 6); });
  for (let k = 0; k < best; k++) { const idx = bs + k + startDow, col = Math.floor(idx / 7), row = idx % 7; c.sq(ox + col * pitch, oy + row * pitch, 15, T.acc2, 2800 + k * 60); }
  const ly = oy + 7 * pitch + 36;
  c.text(36, ly, best ? `Longest streak: ${best} days (${fmtDate(days[bs].date)} to ${fmtDate(days[bs + best - 1].date)})` : 'No streak yet', 20, T.text);
  c.text(36, ly + 40, 'Less', 16, T.sub); [0, 2, 3, 5, 6].forEach((s, i) => c.add(`<rect x="${90 + i * 22}" y="${ly + 26}" width="15" height="15" rx="2" fill="${T.scale[s]}"/>`)); c.text(210, ly + 40, 'More', 16, T.sub);
  const px = 1030;
  c.add(`<path d="M${px - 24} 64V290" stroke="${T.border}" stroke-width="2"/>`);
  const blocks = [['TOTAL, 12 MONTHS', total, `${fmtDate(days[0].date)} - ${fmtDate(days[days.length - 1].date)}`],
    ['CURRENT STREAK', cur + (cur === 1 ? ' day' : ' days'), cur ? `${fmtDate(days[ce - cur + 1].date)} - ${fmtDate(days[ce].date)}` : '-'],
    ['LONGEST STREAK', best + (best === 1 ? ' day' : ' days'), best ? `${fmtDate(days[bs].date)} - ${fmtDate(days[bs + best - 1].date)}` : '-']];
  blocks.forEach(([a, v, d], i) => { const y = 84 + i * 80; c.add(`<g class="p" style="animation-delay:${400 + i * 250}ms">`); c.text(px, y, a, 15, T.sub); c.text(px, y + 34, v, 32, i === 2 ? T.acc2 : T.text); c.text(px, y + 56, d, 13, T.sub); c.add('</g>'); });
  return [c, `Contribution streak: ${total} contributions in 12 months, current streak ${cur} days, longest streak ${best} days${SAMPLE ? ' (sample data)' : ''}`];
}

function projectsTitle(m) {
  const c = new Card(1280, 110, m), T = c.T;
  c.label('$ ls ./projects');
  c.text(36, 88, 'PROJECTS', 40, T.text, 'class="p" style="animation-delay:200ms"');
  for (let i = 0; i < 12; i++) c.sq(900 + i * 28, 56 + (i % 3) * 0, 22, T.scale[1 + (i % 6)], 300 + i * 70);
  return [c, 'Projects'];
}

function project(m, pr) {
  const c = new Card(630, 250, m), T = c.T;
  c.text(32, 58, pr.title, 28, T.acc, 'class="p" style="animation-delay:100ms"');
  for (let i = 0; i < 5; i++) c.sq(488 + i * 26, 38, 20, T.scale[2 + i], 200 + i * 90);
  wrap(pr.desc, 46).slice(0, 3).forEach((ln, i) => c.text(32, 104 + i * 28, ln, 19, T.text, `class="p" style="animation-delay:${400 + i * 150}ms"`));
  let x = 32;
  pr.tags.forEach((t, i) => { const w = t.length * 9.6 + 22; c.add(`<g class="p" style="animation-delay:${900 + i * 120}ms"><rect x="${x}" y="170" width="${w}" height="28" rx="6" fill="${T.panel}" stroke="${T.border}"/>`); c.text(x + w / 2, 190, t, 16, T.sub, 'text-anchor="middle"'); c.add('</g>'); x += w + 10; });
  c.add(`<rect x="32" y="214" width="14" height="14" rx="3" fill="${T.acc2}"/>`); c.text(56, 227, pr.lang, 17, T.sub);
  return [c, `${pr.title}: ${pr.desc}`];
}

function linkCard(m, l) {
  const c = new Card(630, 110, m), T = c.T;
  icon(c, l.label, l.icon, 36, 27, 56);
  c.text(116, 58, l.label.toUpperCase(), 28, T.text); c.text(116, 86, '@' + l.handle, 18, T.sub);
  for (let i = 0; i < 4; i++) c.sq(520 + i * 22, 44, 16, T.scale[3 + i], 100 + i * 80);
  return [c, `${l.label}: ${l.handle}`];
}

function footer(m) {
  const c = new Card(1280, 190, m), T = c.T;
  c.text(40, 62, '$ git push origin main', 26, T.acc);
  const n = 48; for (let i = 0; i < n; i++) c.sq(40 + i * 24.5, 90, 20, T.scale[1 + Math.floor((i / n) * 6)], 600 + i * 55);
  c.text(40, 160, 'Everything up-to-date', 26, T.text, 'class="p" style="animation-delay:3500ms"');
  return [c, 'git push origin main, Everything up-to-date'];
}

// ---------- build ----------
LEVELS = await photoLevels();
const cardsDir = path.join(here, 'cards'); fs.rmSync(cardsDir, { recursive: true, force: true }); fs.mkdirSync(cardsDir, { recursive: true });
const registry = {};
const defs = [
  ['header', header], ['about', about], ['stack', stack], ['stats', stats], ['languages', languages], ['streak', streakCard], ['projects-title', projectsTitle],
  ...cfg.projects.map((p, i) => [`project-${i}`, (m) => project(m, p)]),
  ...cfg.links.map((l, i) => [`link-${i}`, (m) => linkCard(m, l)]),
  ['footer', footer],
];
for (const m of ['light', 'dark']) for (const [name, fn] of defs) {
  const [card, alt] = fn(m); registry[name] = alt;
  fs.writeFileSync(path.join(cardsDir, `${name}-${m}.svg`), await card.svg(alt));
}

// ---------- README + preview ----------
const U = cfg.username;
function layout(img) {
  const half = (names) => `<p align="center">\n${names.join('\n')}\n</p>`;
  const full = (n) => `<p align="center">\n${img(n, '100%')}\n</p>`;
  const projImgs = cfg.projects.map((p, i) => img(`project-${i}`, '49%', `https://github.com/${U}/${p.repo}`));
  const linkImgs = cfg.links.map((l, i) => img(`link-${i}`, '49%', l.url));
  return [full('header'), full('about'), full('stack'), half([img('stats', '49%'), img('languages', '49%')]), full('streak'), full('projects-title'),
    half(projImgs.slice(0, 2)), projImgs.length > 2 ? half(projImgs.slice(2, 4)) : '', half(linkImgs), full('footer')].filter(Boolean).join('\n\n') + '\n';
}
const picture = (n, w, href) => { const p = `<picture>\n<source media="(prefers-color-scheme: light)" srcset="profile/cards/${n}-light.svg">\n<source media="(prefers-color-scheme: dark)" srcset="profile/cards/${n}-dark.svg">\n<img src="profile/cards/${n}-dark.svg" alt="${esc(registry[n])}" width="${w}">\n</picture>`; return href ? `<a href="${href}">${p}</a>` : p; };
fs.writeFileSync(path.join(root, 'README.md'), layout(picture));
const pv = (mode) => layout((n, w, href) => { const i = `<img src="cards/${n}-${mode}.svg" alt="${esc(registry[n])}" width="${w}">`; return href ? `<a href="${href}">${i}</a>` : i; });
fs.writeFileSync(path.join(here, 'preview.html'), `<!doctype html><meta charset="utf-8"><title>Profile preview</title><style>body{margin:0;display:flex;font-family:sans-serif}.c{width:50%;padding:24px 16px;box-sizing:border-box}.d{background:#0d1117;color:#e6edf3}.l{background:#fff;color:#1f2328}.w{width:830px;max-width:100%;margin:auto}h3{margin:0 0 12px}img{max-width:100%;vertical-align:top}p{margin:0 0 8px;font-size:0}</style><div class="c d"><div class="w"><h3>Dark</h3>${pv('dark')}</div></div><div class="c l"><div class="w"><h3>Light</h3>${pv('light')}</div></div>`);
console.log(`Rendered ${defs.length * 2} cards, README.md and profile/preview.html`);
