"""Fetch NFL odds and ESPN FPI projections, keep line history, write site/data.json."""
import json, os, statistics, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ODDS_URL = "https://api.the-odds-api.com/v4/sports/{}/odds/"
SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/{}/scoreboard"
PREDICTOR = ("https://sports.core.api.espn.com/v2/sports/{0}/leagues/{1}/"
             "events/{2}/competitions/{2}/predictor")
# odds key, ESPN path, history file, output file
SPORTS = {"nfl": ("americanfootball_nfl", "football/nfl", "history.json", "data.json"),
          "nba": ("basketball_nba", "basketball/nba", "nba_history.json", "nba.json")}

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def when(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))

def implied(price):
    return -price / (-price + 100) if price < 0 else 100 / (price + 100)

def median(xs):
    return statistics.median(xs) if xs else None

def parse_game(g):
    home, away, books = g["home_team"], g["away_team"], []
    for b in g.get("bookmakers", []):
        row = {"book": b["title"]}
        for m in b.get("markets", []):
            o = {x["name"]: x for x in m["outcomes"]}
            if m["key"] in ("h2h", "spreads") and home in o and away in o:
                key = "ml" if m["key"] == "h2h" else "spread"
                row[key] = {"home": o[home], "away": o[away]}
            elif m["key"] == "totals" and "Over" in o and "Under" in o:
                row["total"] = {"over": o["Over"], "under": o["Under"]}
        books.append(row)
    probs = []
    for r in books:
        if "ml" in r:
            h, a = implied(r["ml"]["home"]["price"]), implied(r["ml"]["away"]["price"])
            probs.append(h / (h + a))
    now = {
        "spread": median([r["spread"]["home"]["point"] for r in books if "spread" in r]),
        "total": median([r["total"]["over"]["point"] for r in books if "total" in r]),
        "prob": median(probs),
    }
    return {"id": g["id"], "home": home, "away": away, "start": g["commence_time"],
            "books": books, "now": now}

def stats(side):
    return {s["name"]: s.get("value") for s in side.get("statistics", [])}

def read_predictor(p, flipped=False):
    """Return (margin, win probability) from the odds feed's home team view."""
    h, a = stats(p.get("homeTeam", {})), stats(p.get("awayTeam", {}))
    if flipped:
        h, a = a, h
    margin = h.get("teamPredPtDiff")
    if margin is None and a.get("teamPredPtDiff") is not None:
        margin = -a["teamPredPtDiff"]
    # ESPN sometimes lists numbers under one team only.
    prob = h.get("gameProjection")
    if prob is None and a.get("gameProjection") is not None:
        prob = 100 - float(a["gameProjection"])
    return margin, None if prob is None else float(prob) / 100

def team(name):
    return "Los Angeles Clippers" if name == "LA Clippers" else name

def add_fpi(games, espn):
    if not games:
        return []
    # One request per US game date; ESPN rejected the date-range form.
    dates = sorted({f'{when(g["start"]) - timedelta(hours=5):%Y%m%d}' for g in games})
    events = []
    try:
        for d in dates:
            events += get(f"{SCOREBOARD.format(espn)}?dates={d}")["events"]
    except Exception as e:
        return [f"ESPN schedule unavailable: {e}"]
    lookup = {}
    for ev in events:
        sides = {c["homeAway"]: team(c["team"]["displayName"])
                 for c in ev["competitions"][0]["competitors"]}
        lookup[(sides["home"], sides["away"])] = (ev["id"], False)
        lookup.setdefault((sides["away"], sides["home"]), (ev["id"], True))
    missed = 0
    for g in games:
        found = lookup.get((g["home"], g["away"]))
        try:
            margin, prob = read_predictor(get(PREDICTOR.format(*espn.split("/"), found[0])), found[1])
            g["fpi"] = {"margin": margin, "prob": prob}
            missed += margin is None
        except Exception:
            missed += 1
    return [f"No ESPN projection for {missed} game(s)"] if missed else []

def update_history(history, games, stamp):
    for g in games:
        h = history.setdefault(g["id"], {"home": g["home"], "away": g["away"], "snaps": []})
        h["start"] = g["start"]
        snap = {"t": stamp, **g["now"], "fpi": g.get("fpi", {}).get("margin")}
        h["snaps"].append(snap)

def run(sport, key):
    odds_key, espn, history_file, out_file = SPORTS[sport]
    q = urllib.parse.urlencode({"apiKey": key, "regions": "us",
        "markets": "h2h,spreads,totals", "oddsFormat": "american"})
    now = datetime.now(timezone.utc)
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    # Skip games already started so live odds never pollute the closing line.
    games = [parse_game(g) for g in get(f"{ODDS_URL.format(odds_key)}?{q}")
             if when(g["commence_time"]) > now]
    games.sort(key=lambda g: g["start"])
    warnings = add_fpi(games, espn)
    path = Path(history_file)
    history = json.loads(path.read_text()) if path.exists() else {}
    update_history(history, games, stamp)
    path.write_text(json.dumps(history, separators=(",", ":")))
    Path(out_file).write_text(json.dumps(
        {"updated": stamp, "warnings": warnings, "games": games, "history": history}))
    print(f"{sport}: {len(games)} games. {' '.join(warnings)}")

def main():
    key = os.environ["ODDS_API_KEY"]
    for sport in os.environ.get("SPORTS", "nfl nba").split():
        if sport in SPORTS:
            run(sport, key)

if __name__ == "__main__":
    main()
