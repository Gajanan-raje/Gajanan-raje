#!/usr/bin/env python3
"""Fetch real GitHub contributions and pinned repositories into data/*.json.

Fail-closed behavior:
- Validates API responses before touching disk.
- Writes atomically via temp file + os.replace() to prevent partial corruption.
- Never overwrites existing valid real data (sample: false) on failure or missing token.
- If no valid existing data exists and fetching fails, exits non-zero instead of
  fabricating sample or zero-placeholder data.
"""
import json
import os
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
USER = "Gajanan-raje"

QUERY = """query($u:String!,$fy:DateTime!,$fr:DateTime!,$to:DateTime!){user(login:$u){repositories(first:1,privacy:PUBLIC,ownerAffiliations:OWNER){totalCount} pinnedItems(first:6,types:[REPOSITORY]){nodes{... on Repository{name description url stargazerCount primaryLanguage{name color}}}} year:contributionsCollection(from:$fy,to:$to){contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}} recent:contributionsCollection(from:$fr,to:$to){contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}"""


def _is_valid_contributions(obj):
    if not isinstance(obj, dict) or obj.get("sample") is not False:
        return False
    required_int = ("year", "year_total", "current_streak", "longest_streak", "active_days")
    if not all(isinstance(obj.get(k), int) and not isinstance(obj.get(k), bool) and obj.get(k) >= 0 for k in required_int):
        return False
    return (
        isinstance(obj.get("year_days"), list)
        and isinstance(obj.get("recent_days"), list)
        and isinstance(obj.get("months"), list)
    )


def _is_valid_repos(obj):
    if not isinstance(obj, dict) or obj.get("sample") is not False:
        return False
    total = obj.get("public_repos")
    if not isinstance(total, int) or isinstance(total, bool) or total < 0:
        return False
    return isinstance(obj.get("pinned"), list)


def has_valid_existing_data(data_dir=DATA_DIR):
    """Return True only if both existing JSON files are valid real data (sample: false)."""
    c_path = data_dir / "contributions.json"
    r_path = data_dir / "repos.json"
    if not (c_path.exists() and r_path.exists()):
        return False
    try:
        c = json.loads(c_path.read_text(encoding="utf-8"))
        r = json.loads(r_path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return False
    return _is_valid_contributions(c) and _is_valid_repos(r)


def atomic_write_json(path, payload):
    """Atomically write JSON to path using a temp file in the same directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            tmp_file.write(text)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _extract_days(calendar):
    if not isinstance(calendar, dict) or not isinstance(calendar.get("weeks"), list):
        raise ValueError("Invalid contributionCalendar structure")
    days = []
    for week in calendar["weeks"]:
        if not isinstance(week, dict) or not isinstance(week.get("contributionDays"), list):
            raise ValueError("Invalid week structure in contributionCalendar")
        for day in week["contributionDays"]:
            if not isinstance(day, dict) or not isinstance(day.get("date"), str):
                raise ValueError("Invalid contributionDay entry")
            count = day.get("contributionCount")
            if not isinstance(count, int) or isinstance(count, bool) or count < 0:
                raise ValueError("Invalid contributionCount value")
            # Validate ISO date format
            date.fromisoformat(day["date"])
            days.append({"date": day["date"], "count": count})
    return days


def parse_response(res, today):
    """Validate GraphQL payload and build (contributions_dict, repos_dict)."""
    if not isinstance(res, dict):
        raise ValueError("API response must be a JSON object")
    if res.get("errors"):
        raise RuntimeError(f"GraphQL errors: {res['errors']}")
    data = res.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("user"), dict):
        raise ValueError("Missing data.user object in API response")

    user = data["user"]
    repo_count = user.get("repositories", {}).get("totalCount")
    if not isinstance(repo_count, int) or isinstance(repo_count, bool) or repo_count < 0:
        raise ValueError("Invalid repositories.totalCount")

    year_cal = user.get("year", {}).get("contributionCalendar")
    recent_cal = user.get("recent", {}).get("contributionCalendar")
    year_total = year_cal.get("totalContributions") if isinstance(year_cal, dict) else None
    if not isinstance(year_total, int) or isinstance(year_total, bool) or year_total < 0:
        raise ValueError("Invalid year contribution total")

    year_days = [d for d in _extract_days(year_cal) if d["date"].startswith(str(today.year))]
    recent_days = _extract_days(recent_cal)
    if not recent_days:
        raise ValueError("No recent contribution days returned")

    counts_by_date = {d["date"]: d["count"] for d in recent_days}
    months_map = {}
    for entry in recent_days:
        key = entry["date"][:7]
        months_map[key] = months_map.get(key, 0) + entry["count"]

    cursor = today if counts_by_date.get(today.isoformat(), 0) > 0 else today - timedelta(days=1)
    current_streak = 0
    while counts_by_date.get(cursor.isoformat(), 0) > 0:
        current_streak += 1
        cursor -= timedelta(days=1)

    longest_streak = run = 0
    for entry in sorted(recent_days, key=lambda x: x["date"]):
        run = run + 1 if entry["count"] > 0 else 0
        longest_streak = max(longest_streak, run)

    months = [
        {"month": datetime.strptime(k, "%Y-%m").strftime("%b"), "count": v}
        for k, v in sorted(months_map.items())
    ][-12:]

    pinned_nodes = user.get("pinnedItems", {}).get("nodes")
    if not isinstance(pinned_nodes, list):
        raise ValueError("Invalid pinnedItems.nodes")

    pins = []
    for node in pinned_nodes:
        if not node:
            continue
        if not isinstance(node, dict) or not node.get("name") or not node.get("url"):
            raise ValueError("Invalid pinned repository node")
        stars = node.get("stargazerCount", 0)
        if not isinstance(stars, int) or isinstance(stars, bool) or stars < 0:
            raise ValueError("Invalid stargazerCount")
        lang = node.get("primaryLanguage") or {}
        pins.append(
            {
                "name": node["name"],
                "description": node.get("description") or "",
                "url": node["url"],
                "stars": stars,
                "language": lang.get("name") or "Not specified",
                "language_color": lang.get("color") or "#1F4BFF",
            }
        )

    contributions = {
        "sample": False,
        "year": today.year,
        "year_total": year_total,
        "year_days": year_days,
        "recent_days": recent_days,
        "months": months,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "active_days": sum(1 for v in counts_by_date.values() if v > 0),
        "busiest_day": max(recent_days, key=lambda x: x["count"], default=None),
    }
    repos = {
        "sample": False,
        "public_repos": repo_count,
        "pinned": pins,
    }
    return contributions, repos


def _handle_failure(reason, data_dir):
    if has_valid_existing_data(data_dir):
        print(
            f"WARNING: Live fetch failed ({reason}). Preserving existing valid real data unchanged.",
            file=sys.stderr,
        )
        return 0
    print(
        f"ERROR: Live fetch failed ({reason}) and no valid existing real data is available. Refusing to generate sample/placeholder data.",
        file=sys.stderr,
    )
    return 1


def run_fetch(data_dir=DATA_DIR, token=None, today=None, opener=urlopen):
    """Fetch and atomically persist live GitHub data. Returns process exit code."""
    token = os.getenv("GITHUB_TOKEN", "") if token is None else token
    today = date.today() if today is None else today

    if not token:
        return _handle_failure("GITHUB_TOKEN missing", data_dir)

    year_start = date(today.year, 1, 1)
    recent_start = today - timedelta(days=364)
    body = {
        "query": QUERY,
        "variables": {
            "u": USER,
            "fy": year_start.isoformat() + "T00:00:00Z",
            "fr": recent_start.isoformat() + "T00:00:00Z",
            "to": datetime.now(timezone.utc).isoformat(),
        },
    }
    req = Request(
        "https://api.github.com/graphql",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "profile-cards",
        },
    )

    try:
        with opener(req, timeout=30) as resp:
            raw = resp.read()
        res = json.loads(raw)
        contributions, repos = parse_response(res, today)
        if not (_is_valid_contributions(contributions) and _is_valid_repos(repos)):
            raise ValueError("Constructed payload failed internal validation")
        atomic_write_json(data_dir / "contributions.json", contributions)
        atomic_write_json(data_dir / "repos.json", repos)
        print(
            f"Fetched live data: {contributions['year_total']} year contributions; {len(repos['pinned'])} pinned repositories."
        )
        return 0
    except (HTTPError, URLError, TimeoutError, ValueError, KeyError, TypeError, RuntimeError, OSError) as exc:
        return _handle_failure(str(exc), data_dir)


def main():
    sys.exit(run_fetch())


if __name__ == "__main__":
    main()
