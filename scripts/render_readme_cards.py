#!/usr/bin/env python3
import os,json,base64,html,re,subprocess
from pathlib import Path
from datetime import date
from fontTools.ttLib import TTFont
R=Path(__file__).resolve().parents[1];D=R/"data";C=R/"cards";P=R/"preview"
PAPER="#F5F1E8";INK="#15130F";BLUE="#1F4BFF";RED="#E5483B";YELLOW="#F4C430";STATIC=os.getenv("STATIC")=="1"
def esc(x):return html.escape(str(x),quote=True)
def load(p,d):
 try:return json.loads(p.read_text())
 except:return d
def font(key,path,family):
 f=TTFont(path);n=f["name"].names;fam=[x.toUnicode() for x in n if x.nameID==1];sub=[x.toUnicode() for x in n if x.nameID==2];italic=bool(f["OS/2"].fsSelection&1) or bool(f["post"].italicAngle)
 if family not in fam or f["OS/2"].usWeightClass!=400 or italic or not any(x.lower() in ("book","regular") for x in sub):raise RuntimeError(f"Wrong font metadata {path}: {fam}/{sub}")
 out=C/f"{key}.woff";chars="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 .,;:!?@#&%+-_()/|[]{}'’“”<>éèêàùçÉÀ•→₹";unicodes=",".join(f"U+{ord(ch):04X}" for ch in sorted(set(chars)))
 subprocess.run(["pyftsubset",path,"--output-file="+str(out),"--flavor=woff","--unicodes="+unicodes,"--layout-features=*","--name-IDs=*","--name-languages=*"],check=True)
 return "data:font/woff;base64,"+base64.b64encode(out.read_bytes()).decode()
def fonts():return {k:font(k,p,n) for k,p,n in [("serif","/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf","DejaVu Serif"),("sans","/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf","DejaVu Sans"),("mono","/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf","DejaVu Sans Mono")]}
def style(F):return f"""@font-face{{font-family:S;src:url('{F['serif']}')}}@font-face{{font-family:B;src:url('{F['sans']}')}}@font-face{{font-family:M;src:url('{F['mono']}')}}.s{{font-family:S}}.b{{font-family:B}}.m{{font-family:M}}@keyframes shine{{0%,65%{{transform:translateX(-140%)}}90%,100%{{transform:translateX(140%)}}}}@keyframes rise{{from{{opacity:0;transform:translateY(40px) rotate(5deg)}}to{{opacity:1;transform:translateY(0) rotate(0)}}}}@keyframes pop{{from{{opacity:0;transform:scale(.2)}}to{{opacity:1;transform:scale(1)}}}}@keyframes grow{{from{{transform:scaleY(0)}}to{{transform:scaleY(1)}}}}@keyframes pulse{{to{{opacity:0;transform:scale(2.4)}}}}@keyframes nudge{{0%,80%,100%{{transform:translateX(0)}}88%{{transform:translateX(5px)}}94%{{transform:translateX(0)}}}}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}"""
def svg(w,h,F):return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><style><![CDATA[{style(F)}]]></style><rect width="{w}" height="{h}" fill="{PAPER}"/>'
def tag(sample):return f'<rect x="748" y="15" width="130" height="24" rx="12" fill="{RED}"/><text x="813" y="31" text-anchor="middle" class="b" font-size="11" fill="{PAPER}">SAMPLE DATA</text>' if sample else ""
def num(x,y,v,delay,size=28,color=INK):
 v=max(0,int(v))
 if STATIC:return f'<text x="{x}" y="{y}" class="s" font-size="{size}" fill="{color}">{v:,}</text>'
 vals=sorted(set(int(v*i/24) for i in range(25)));a=[]
 for i,n in enumerate(vals):
  t=delay+i*.045;hide="" if i==len(vals)-1 else f'<set attributeName="visibility" to="hidden" begin="{t+.045:.3f}s" dur=".001s" fill="freeze"/>'
  a.append(f'<text x="{x}" y="{y}" class="s" font-size="{size}" fill="{color}" visibility="hidden">{n:,}<set attributeName="visibility" to="visible" begin="{t:.3f}s" dur=".001s" fill="freeze"/>{hide}</text>')
 return "".join(a)
def hero(d,F):
 a=[svg(900,350,F),'<text x="42" y="42" class="m" font-size="12" fill="#77736B">PERSONAL PROFILE / 2026</text>','<text x="42" y="126" class="s" font-size="68" fill="#15130F">Gajanan</text>','<text x="42" y="198" class="s" font-size="68" fill="#1F4BFF">Raje</text>']
 if not STATIC:a.append('<rect x="150" y="139" width="190" height="70" fill="#fff" opacity=".35" style="animation:shine 5s infinite"/>')
 a+=['<text x="45" y="237" class="b" font-size="19" fill="#15130F">BCA student | AI &amp; Data Analytics</text>','<text x="45" y="264" class="m" font-size="13" fill="#77736B">Nanded, Maharashtra, India</text>'];x=44
 for s in ["Python","Pandas","Power BI","SQL","AI"]:
  w=max(62,len(s)*9+24);a += [f'<rect x="{x}" y="286" width="{w}" height="32" rx="16" fill="none" stroke="{BLUE}"/>',f'<text x="{x+w/2}" y="307" text-anchor="middle" class="b" font-size="13" fill="{BLUE}">{s}</text>'];x+=w+9
 a += [f'<rect x="548" y="34" width="310" height="282" rx="10" fill="{INK}"/>','<circle cx="570" cy="56" r="5" fill="#E5483B"/><circle cx="588" cy="56" r="5" fill="#F4C430"/><circle cx="606" cy="56" r="5" fill="#62B56A"/>','<text x="628" y="60" class="m" font-size="11" fill="#F5F1E8">gajanan@portfolio:~</text>']
 p=R/"assets/portrait.txt";lines=p.read_text().splitlines()[:12] if p.exists() else ["$ whoami","gajanan-raje","$ focus --now","AI / DATA ANALYTICS","$ tools","python  pandas  sql","power-bi  web","$ status","building &amp; learning"]
 for i,line in enumerate(lines):a.append(f'<text x="570" y="{96+i*23}" class="m" font-size="13" fill="#F5F1E8" opacity="0">{esc(line[:42])}<set attributeName="opacity" to="1" begin="{"0" if STATIC else str(1+i*.36)}s" dur=".01s" fill="freeze"/></text>')
 a += [tag(d.get("sample")),"</svg>"];return "".join(a)
THEME=".bg{fill:#FFFFFF;stroke:#D9DBE1}.tx{fill:#2C2E33}.mu{fill:#5C616B}.ik{fill:#B23A22}.ac{fill:#F06548}.c0{fill:#E8E9ED}.c1{fill:#FFC9BC}.c2{fill:#F06548}.c3{fill:#B23A22}@media(prefers-color-scheme:dark){.bg{fill:#2B2F36;stroke:#434954}.tx{fill:#E4E6EA}.mu{fill:#A7ADB8}.ik{fill:#FF8E75}.c0{fill:#3A404A}.c1{fill:#7A4035}.c2{fill:#F06548}.c3{fill:#FFB4A3}}"
def card(w,h,F,label):return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}"><style><![CDATA[{style(F)}{THEME}]]></style><rect x="1" y="1" width="{w-2}" height="{h-2}" rx="10" class="bg" stroke-width="1.5"/>'
def badge(w,sample):return f'<rect x="{w-126}" y="{10}" width="112" height="20" rx="10" fill="#B23A22"/><text x="{w-70}" y="24" text-anchor="middle" class="b" fill="#FFFFFF" font-size="10">SAMPLE DATA</text>' if sample else ""
def graph(d,F):
 total=f'{d.get("year_total",0):,} contributions this year'
 a=[card(900,196,F,"Contribution graph: "+total),'<rect x="34" y="20" width="32" height="4" class="ac"/>','<text x="34" y="50" class="b tx" font-size="20" font-weight="700">Contributions</text>',f'<text x="866" y="50" text-anchor="end" class="b ik" font-size="14">{total}</text>'];days=d.get("year_days",[])
 for v in days:
  try:dt=date.fromisoformat(v["date"])
  except:continue
  col=(dt-date(dt.year,1,1)).days//7;row=dt.weekday();n=v["count"];c="c0" if n==0 else "c1" if n<3 else "c2" if n<6 else "c3"
  a.append(f'<rect x="{48+col*15}" y="{80+row*14}" width="11" height="11" rx="2" class="{c}"/>')
  if dt.day==1:a.append(f'<text x="{48+col*15}" y="72" class="m mu" font-size="10">{dt.strftime("%b")}</text>')
 # badge sits left of the total so both stay readable
 a += [f'<g transform="translate(-260,28)">{badge(900,d.get("sample"))}</g>',"</svg>"];return "".join(a)
def monthly(d,F):
 ms=d.get("months",[])[-12:];ms=[{"month":"—","count":0}]*(12-len(ms))+ms;vals=[int(x.get("count",0)) for x in ms];best=max(vals or [0]);bi=vals.index(best) if vals else 0;a=[svg(900,340,F),'<text x="34" y="42" class="s" font-size="29" fill="#15130F">Monthly activity</text>'];mx=max(vals+[1])
 for i,m in enumerate(ms):
  v=int(m.get("count",0));x=46+i*57;h=max(3,145*v/mx);y=246-h;c=BLUE if i==bi and best else "#BDB7AA";anim="" if STATIC else f'style="transform-origin:{x+17}px 246px;animation:grow .55s {8.6+i*.075:.2f}s both"'
  a.append(f'<rect x="{x}" y="{y:.1f}" width="34" height="{h:.1f}" rx="4" fill="{c}" {anim}/><text x="{x+17}" y="266" text-anchor="middle" class="m" font-size="10" fill="#77736B">{esc(str(m.get("month",""))[-3:])}</text>')
  if i==bi and best:a.append(f'<text x="{x+17}" y="{max(83,y-9):.1f}" text-anchor="middle" class="s" font-size="18" fill="{BLUE}">{v}</text>')
 for i,(label,key) in enumerate([("CURRENT STREAK","current_streak"),("LONGEST STREAK","longest_streak"),("ACTIVE DAYS","active_days")]):
  y=86+i*64;a += [f'<text x="755" y="{y}" class="m" font-size="10" fill="#77736B">{label}</text>',num(755,y+29,d.get(key,0),10.2+i*.3,23),f'<text x="812" y="{y+28}" class="b" font-size="11" fill="#77736B">days</text>']
 b=d.get("busiest_day") or {};a += ['<text x="755" y="292" class="m" font-size="10" fill="#77736B">BUSIEST DAY</text>',f'<text x="755" y="315" class="b" font-size="14" fill="{INK}">{esc(b.get("date","—"))} · {b.get("count",0)}</text>',tag(d.get("sample")),"</svg>"];return "".join(a)
def tile(k,v,F,delay,sample=False):
 c={"BUILD":BLUE,"DATA":RED,"LEARN":YELLOW}[k];label={"BUILD":"PUBLIC REPOSITORIES","DATA":"CONTRIBUTIONS THIS YEAR","LEARN":"ACTIVE DAYS"}[k];a=[svg(300,230,F),f'<g style="'+("" if STATIC else f'animation:rise .9s {delay}s both')+'">',f'<rect x="2" y="2" width="296" height="226" rx="12" fill="{PAPER}" stroke="{c}" stroke-width="2.5"/>',f'<circle cx="274" cy="30" r="13" fill="none" stroke="{c}" '+("" if STATIC else 'style="animation:pulse 2.3s infinite"')+'/>',f'<text x="24" y="48" class="m" font-size="13" fill="{c}">{k}</text>',f'<text x="24" y="78" class="b" font-size="10" fill="#77736B">{label}</text>',num(24,151,v,delay+.8,52),f'<path d="M24 180H270" stroke="{c}" stroke-width="2"/>','<text x="24" y="207" class="b" font-size="13" fill="#15130F">EXPLORE</text>',f'<path d="M258 199h12m-5 -5l5 5 -5 5" stroke="{c}" fill="none" '+("" if STATIC else 'style="animation:nudge 3.8s infinite"')+'/>']
 if not STATIC:a.append('<rect width="300" height="230" fill="#fff" opacity=".2" style="animation:shine 5s infinite"/>')
 a+=['</g></svg>'];return "".join(a)
def repo(r,i,F,sample=False):
 name=r["name"];desc=r.get("description") or "No description provided on GitHub.";parts=re.split(r"([-_])",name);lines=[];cur=""
 for p in parts:
  if cur and len(cur+p)>25:lines.append(cur);cur=p
  else:cur+=p
 if cur:lines.append(cur)
 a=[card(440,180,F,name),'<rect x="22" y="20" width="24" height="4" class="ac"/>',f'<text x="414" y="28" text-anchor="end" class="m mu" font-size="10">PINNED {i:02d}</text>']
 for j,l in enumerate(lines[:2]):a.append(f'<text x="22" y="{62+j*26}" class="b tx" font-size="20" font-weight="700">{esc(l)}</text>')
 a += [f'<text x="22" y="122" class="b mu" font-size="12">{esc(desc if len(desc)<=52 else desc[:51].rstrip()+"…")}</text>',f'<circle cx="27" cy="152" r="5" fill="{esc(r.get("language_color") or "#8A8F98")}"/>',f'<text x="40" y="156" class="m tx" font-size="11">{esc(r.get("language") or "Not specified")}</text>',f'<text x="414" y="156" text-anchor="end" class="m tx" font-size="11">★ {int(r.get("stars",0))}</text>',f'<g transform="translate(-70,2)">{badge(440,sample)}</g>',"</svg>"];return "".join(a)
def main():
 C.mkdir(exist_ok=True);D.mkdir(exist_ok=True);d=load(D/"contributions.json",{"sample":True});r=load(D/"repos.json",{"sample":True,"pinned":[]});d["sample"]=r["sample"]=bool(d.get("sample",True) or r.get("sample",True));F=fonts()
 specs=[("hero.svg",hero(d,F)),("contributions.svg",graph(d,F)),("monthly.svg",monthly(d,F))]
 for k,key in [("BUILD","public_repos"),("DATA","year_total"),("LEARN","active_days")]:specs.append((f"tile-{k.lower()}.svg",tile(k,r.get(key,d.get(key,0)),F,13+len(specs)*.15,d['sample'])))
 pins=r.get("pinned",[])[:6]
 for i,x in enumerate(pins,1):specs.append((f"repo-{i}.svg",repo(x,i,F,d['sample'])))
 import xml.etree.ElementTree as ET
 for fn,animated in specs:
  outputs=[(P/"cards"/fn,animated)] if STATIC else [(C/fn,animated),(P/"cards"/fn,animated)]
  for path,content in outputs:
   path.parent.mkdir(parents=True,exist_ok=True)
   path.write_text(content,encoding="utf-8");root=ET.parse(path).getroot()
   if re.search(r"<\s*script\b",content,re.I):raise RuntimeError("Script element in "+str(path))
   if any(k.endswith("href") and not v.startswith("data:") for e in root.iter() for k,v in e.attrib.items()):raise RuntimeError("External href in "+str(path))
 read=(R/"README.md").read_text();start="<!-- GENERATED_REPO_CARDS_START -->";end="<!-- GENERATED_REPO_CARDS_END -->";block=start+"\n"+"\n".join(f'<a href="{esc(x["url"])}"><img src="cards/repo-{i}.svg" width="49.5%" alt="{esc(x["name"])} repository card"/></a>' for i,x in enumerate(pins,1))+"\n"+( "" if pins else "<p>No public pinned repositories found. Pin up to six on GitHub.</p>")+end;(R/"README.md").write_text(re.sub(re.escape(start)+r".*?"+re.escape(end),block,read,flags=re.S))
 page=['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Profile preview</title><style>body{background:#eee9df;margin:24px}.stack{max-width:900px;margin:auto;display:flex;flex-direction:column;gap:18px}.tiles{display:flex;gap:1.25%}.tiles img{width:32.5%}.repos{display:grid;grid-template-columns:1fr 1fr;gap:10px}.repos img{width:100%}img{height:auto;display:block}</style><main class="stack">']
 page += [f'<img src="cards/{f}" alt="{f}">' for f in ["hero.svg","contributions.svg","monthly.svg"]]+['<section class="tiles">']+[f'<img src="cards/tile-{k}.svg" alt="{k}">' for k in ["build","data","learn"]]+['</section><section class="repos">']+[f'<img src="cards/repo-{i}.svg" alt="{esc(x["name"])}">' for i,x in enumerate(pins,1)]+['</section></main>'];(P/"index.html").parent.mkdir(parents=True,exist_ok=True);(P/"index.html").write_text("".join(page))
 print(f"Validated {len(specs)} SVG cards as XML. sample={d['sample']}")
 try:
  from playwright.sync_api import sync_playwright
  with sync_playwright() as p:
   b=p.chromium.launch();pg=b.new_page(viewport={"width":1000,"height":1500});pg.goto((P/"index.html").resolve().as_uri())
   shots=P/"screenshots";shots.mkdir(exist_ok=True)
   for i,t in enumerate([1000,5000,10000,18000]):pg.wait_for_timeout(t if i==0 else [4000,5000,8000][i-1]);pg.screenshot(path=str(shots/f"animated-{t//1000}s.png"),full_page=True)
   rm=b.new_page(reduced_motion="reduce");rm.goto((P/"index.html").resolve().as_uri());rm.screenshot(path=str(shots/"reduced-motion.png"),full_page=True);b.close()
 except ImportError:
  if os.getenv("REQUIRE_BROWSER")=="1":raise RuntimeError("Playwright missing")
 print("Preview: preview/index.html")
if __name__=="__main__":main()
