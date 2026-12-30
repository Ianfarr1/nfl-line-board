"""Flag player props where the last 5 games lean clearly over or under the current line."""
import csv, io, json, os, re, statistics, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = "https://api.the-odds-api.com/v4/sports/americanfootball_nfl/events"
STATS = ("https://github.com/nflverse/nflverse-data/releases/download/"
         "stats_player/stats_player_week_{}.csv")
# Each market costs 1 API credit per game. Add "player_receptions": "receptions" if you like.
MARKETS = {"player_pass_yds": "passing_yards",
           "player_rush_yds": "rushing_yards",
           "player_reception_yds": "receiving_yards"}
LABELS = {"player_pass_yds": "Passing yds", "player_rush_yds": "Rushing yds",
          "player_reception_yds": "Receiving yds", "player_receptions": "Receptions"}

def get(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return r.read().decode("utf-8")

def clean(name):
    words = re.sub(r"[^a-z ]", "", name.lower().replace("-", " ")).split()
    return "".join(w for w in words if w not in ("jr", "sr", "ii", "iii", "iv", "v"))

def load_logs(season):
    """name -> player_id -> that player's games, oldest first."""
    logs = {}
    for row in csv.DictReader(io.StringIO(get(STATS.format(season)))):
        ids = logs.setdefault(clean(row["player_display_name"]), {})
        ids.setdefault(row["player_id"], []).append(row)
    for ids in logs.values():
        for games in ids.values():
            games.sort(key=lambda r: int(r["week"]))
    return logs

def consensus(event):
    """(market, player) -> median line and the best book for each side."""
    offers = {}
    for book in event.get("bookmakers", []):
        for m in book["markets"]:
            for o in m["outcomes"]:
                if o["name"] in ("Over", "Under") and "point" in o:
                    offers.setdefault((m["key"], o["description"]), []).append(
                        (o["name"], o["point"], o["price"], book["title"]))
    out = {}
    for key, rows in offers.items():
        item = {"line": statistics.median(r[1] for r in rows)}
        for side, sign in (("Over", -1), ("Under", 1)):
            picks = [r for r in rows if r[0] == side]
            if picks:
                # Best number first (low for over, high for under), then best price.
                _, point, price, title = max(picks, key=lambda r: (sign * r[1], r[2]))
                item[side.lower()] = {"point": point, "price": price, "book": title}
        out[key] = item
    return out

def flag(values, line):
    over = sum(v > line for v in values)
    under = sum(v < line for v in values)
    if over >= 4:
        return "Over", over
    if under >= 4:
        return "Under", under
    return None

def build(events, logs):
    found, unmatched = [], 0
    for event in events:
        for (market, player), item in consensus(event).items():
            ids = logs.get(clean(player), {})
            if len(ids) != 1:  # unknown, or two players share the name
                unmatched += 1
                continue
            games = next(iter(ids.values()))[-5:]
            if len(games) < 5:
                continue
            values = [float(g[MARKETS[market]] or 0) for g in games]
            hit = flag(values, item["line"])
            if hit:
                found.append({"player": player, "market": LABELS[market], "side": hit[0],
                    "hits": hit[1], "values": values, "weeks": [int(g["week"]) for g in games],
                    "avg": sum(values) / 5, "game": f'{event["away_team"]} at {event["home_team"]}',
                    "start": event["commence_time"], **item})
    found.sort(key=lambda p: (-p["hits"], p["start"], p["player"]))
    return found, unmatched

def main():
    key = os.environ["ODDS_API_KEY"]
    now = datetime.now(timezone.utc)
    season = now.year if now.month >= 8 else now.year - 1
    logs = load_logs(season)
    upcoming = [e for e in json.loads(get(f"{API}?" + urllib.parse.urlencode({"apiKey": key})))
                if now < datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00"))
                < now + timedelta(days=7)]
    q = urllib.parse.urlencode({"apiKey": key, "regions": "us",
        "markets": ",".join(MARKETS), "oddsFormat": "american"})
    events, failed = [], 0
    for e in upcoming:
        try:
            events.append(json.loads(get(f'{API}/{e["id"]}/odds?{q}')))
        except Exception:
            failed += 1
    if failed and not events:
        raise SystemExit("All prop requests failed (check remaining API credits).")
    props, unmatched = build(events, logs)
    Path("props.json").write_text(json.dumps({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "failed": failed, "unmatched": unmatched, "props": props}))
    print(f"{len(props)} flagged, {unmatched} unmatched, {failed} games failed")

if __name__ == "__main__":
    main()
