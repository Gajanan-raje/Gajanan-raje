#!/usr/bin/env python3
import os,json,sys
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import URLError,HTTPError
R=Path(__file__).resolve().parents[1];D=R/"data";USER="Gajanan-raje"
def has_live_data():
 try:return all(json.loads((D/n).read_text()).get("sample") is False for n in ("contributions.json","repos.json"))
 except (OSError,ValueError):return False
def sample(reason):
 if has_live_data():sys.exit(f"Refresh failed ({reason}). Keeping the last successful data and cards.")
 D.mkdir(exist_ok=True);today=date.today()
 c={"sample":True,"reason":reason,"year":today.year,"year_total":0,"year_days":[],"recent_days":[],"months":[],"current_streak":0,"longest_streak":0,"active_days":0,"busiest_day":None};r={"sample":True,"reason":reason,"public_repos":0,"pinned":[]}
 (D/"contributions.json").write_text(json.dumps(c,indent=2)+"\n");(D/"repos.json").write_text(json.dumps(r,indent=2)+"\n");print("Sample data: zero placeholders only.")
def main():
 token=os.getenv("GITHUB_TOKEN","")
 if not token:sample("GITHUB_TOKEN missing");return
 today=date.today();year=date(today.year,1,1);recent=today-timedelta(days=364)
 q="""query($u:String!,$fy:DateTime!,$fr:DateTime!,$to:DateTime!){user(login:$u){repositories(first:1,privacy:PUBLIC,ownerAffiliations:OWNER){totalCount} pinnedItems(first:6,types:[REPOSITORY]){nodes{... on Repository{name description url stargazerCount primaryLanguage{name color}}}} year:contributionsCollection(from:$fy,to:$to){contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}} recent:contributionsCollection(from:$fr,to:$to){contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""
 body={"query":q,"variables":{"u":USER,"fy":year.isoformat()+"T00:00:00Z","fr":recent.isoformat()+"T00:00:00Z","to":datetime.now(timezone.utc).isoformat()}}
 req=Request("https://api.github.com/graphql",data=json.dumps(body).encode(),headers={"Authorization":"Bearer "+token,"Content-Type":"application/json","User-Agent":"profile-cards"})
 try:
  with urlopen(req,timeout=30) as f:res=json.loads(f.read())
  if res.get("errors"):raise RuntimeError(str(res["errors"]))
  u=res["data"]["user"]
  def days(cal):return [{"date":d["date"],"count":int(d["contributionCount"])} for w in cal["weeks"] for d in w["contributionDays"]]
  yd=[d for d in days(u["year"]["contributionCalendar"]) if d["date"].startswith(str(today.year))];rd=days(u["recent"]["contributionCalendar"]);mp={d["date"]:d["count"] for d in rd};months={}
  for x in rd:
   k=x["date"][:7];months[k]=months.get(k,0)+x["count"]
  cursor=today if mp.get(today.isoformat(),0) else today-timedelta(days=1);streak=0
  while mp.get(cursor.isoformat(),0)>0:streak+=1;cursor-=timedelta(days=1)
  longest=run=0
  for x in sorted(rd,key=lambda z:z["date"]):run=run+1 if x["count"] else 0;longest=max(longest,run)
  from datetime import datetime as dt
  ms=[{"month":dt.strptime(k,"%Y-%m").strftime("%b"),"count":v} for k,v in sorted(months.items())][-12:]
  pins=[]
  for x in u["pinnedItems"]["nodes"]:
   if x:
    lang=x.get("primaryLanguage") or {};pins.append({"name":x["name"],"description":x.get("description") or "","url":x["url"],"stars":x["stargazerCount"],"language":lang.get("name") or "Not specified","language_color":lang.get("color") or "#1F4BFF"})
  c={"sample":False,"year":today.year,"year_total":u["year"]["contributionCalendar"]["totalContributions"],"year_days":yd,"recent_days":rd,"months":ms,"current_streak":streak,"longest_streak":longest,"active_days":sum(v>0 for v in mp.values()),"busiest_day":max(rd,key=lambda x:x["count"],default=None)}
  r={"sample":False,"public_repos":u["repositories"]["totalCount"],"pinned":pins};D.mkdir(exist_ok=True);(D/"contributions.json").write_text(json.dumps(c,indent=2)+"\n");(D/"repos.json").write_text(json.dumps(r,indent=2)+"\n");print("Fetched live data:",c["year_total"],"year contributions;",len(pins),"pinned repositories.")
 except (HTTPError,URLError,TimeoutError,ValueError,KeyError,TypeError,RuntimeError) as e:print("Fetch failed:",e,file=sys.stderr);sample(str(e))
if __name__=="__main__":main()
