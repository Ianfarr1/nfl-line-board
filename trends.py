"""Last-10-game trends from free stats. Uses no odds and no API credits."""
import csv, io, json, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

NFL_GAMES = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
NFL_PLAYERS = ("https://github.com/nflverse/nflverse-data/releases/download/"
               "stats_player/stats_player_week_{}.csv")
NBA_BOX = ("https://github.com/sportsdataverse/sportsdataverse-data/releases/download/"
           "espn_nba_player_boxscores/player_box_{}.csv")
NBA_BOARD = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={}"
TEAMS = dict(x.split(":") for x in (
 "ARI:Arizona Cardinals,ATL:Atlanta Falcons,BAL:Baltimore Ravens,BUF:Buffalo Bills,"
 "CAR:Carolina Panthers,CHI:Chicago Bears,CIN:Cincinnati Bengals,CLE:Cleveland Browns,"
 "DAL:Dallas Cowboys,DEN:Denver Broncos,DET:Detroit Lions,GB:Green Bay Packers,"
 "HOU:Houston Texans,IND:Indianapolis Colts,JAX:Jacksonville Jaguars,KC:Kansas City Chiefs,"
 "LA:Los Angeles Rams,LAC:Los Angeles Chargers,LV:Las Vegas Raiders,MIA:Miami Dolphins,"
 "MIN:Minnesota Vikings,NE:New England Patriots,NO:New Orleans Saints,NYG:New York Giants,"
 "NYJ:New York Jets,PHI:Philadelphia Eagles,PIT:Pittsburgh Steelers,SEA:Seattle Seahawks,"
 "SF:San Francisco 49ers,TB:Tampa Bay Buccaneers,TEN:Tennessee Titans,WAS:Washington Commanders"
).split(","))

def rows(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return list(csv.DictReader(io.StringIO(r.read().decode("utf-8"))))

def num(x):
    return float(x) if x not in ("", None, "NA") else None

def nfl_games(games, season, today):
    teams, upcoming = {}, []
    games = sorted((g for g in games if g["season"] == str(season)), key=lambda g: g["gameday"])
    for g in games:
        home, away = TEAMS[g["home_team"]], TEAMS[g["away_team"]]
        hs, as_ = num(g["home_score"]), num(g["away_score"])
        if hs is None:
            if today <= g["gameday"] <= str(date.fromisoformat(today) + timedelta(days=7)):
                upcoming.append({"date": g["gameday"], "home": home, "away": away})
            continue
        # nflverse spread_line is positive when the home team is favored.
        spread, total = num(g["spread_line"]), num(g["total_line"])
        for team, opp, pf, pa, line, at in (
                (home, away, hs, as_, None if spread is None else -spread, "vs"),
                (away, home, as_, hs, spread, "at")):
            teams.setdefault(team, []).append({"date": g["gameday"][5:], "opp": f"{at} {opp}",
                "pf": pf, "pa": pa, "spread": line, "total": total})
    return {t: v[-10:] for t, v in teams.items()}, upcoming

def nba_games(box):
    teams, seen = {}, set()
    for r in sorted(box, key=lambda r: r["game_date"]):
        key = (r["game_id"], r["team_display_name"])
        if key in seen or r["season_type"] not in ("2", "3", "5") or not num(r["team_score"]):
            continue
        seen.add(key)
        teams.setdefault(r["team_display_name"], []).append({"date": r["game_date"][5:],
            "opp": ("vs " if r["home_away"] == "home" else "at ") + r["opponent_team_display_name"],
            "pf": num(r["team_score"]), "pa": num(r["opponent_team_score"])})
    return {t: v[-10:] for t, v in teams.items()}

def nba_upcoming(today):
    out = []
    try:
        for d in (today, today + timedelta(days=1)):
            req = urllib.request.Request(NBA_BOARD.format(f"{d:%Y%m%d}"),
                                         headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                events = json.load(r)["events"]
            for e in events:
                if e["status"]["type"]["state"] != "pre":
                    continue
                s = {c["homeAway"]: c["team"]["displayName"].replace("LA Clippers", "Los Angeles Clippers")
                     for c in e["competitions"][0]["competitors"]}
                out.append({"date": str(d), "home": s["home"], "away": s["away"]})
    except Exception as e:
        print("NBA schedule unavailable:", e)
    return out

def players(table, name, pid, team, order, markets):
    """team -> players with at least 5 games (up to the last 10 shown), one row per stat market."""
    logs = {}
    for r in sorted(table, key=order):
        logs.setdefault(r[pid], []).append(r)
    latest = {}
    for r in table:
        latest[team(r)] = max(latest.get(team(r), order(r)), order(r))
    out = {}
    for games in logs.values():
        last, t = games[-10:], team(games[-1])
        if len(last) < 5:
            continue
        for column, label, minimum in markets:
            values = [num(g[column]) or 0 for g in last]
            avg = sum(values) / len(values)
            if avg < minimum:
                continue
            season = sum(num(g[column]) or 0 for g in games) / len(games)
            out.setdefault(t, []).append({"name": games[-1][name], "market": label, "values": values,
                "avg": round(avg, 1), "season": round(season, 1), "last": order(games[-1]),
                "latest": latest[t]})
    return out

def recent(by_team, is_recent):
    """Drop players who have not appeared lately."""
    return {t: sorted((p for p in v if is_recent(p)), key=lambda p: (p["market"], -p["avg"]))
            for t, v in by_team.items()}

def main():
    now = datetime.now(timezone.utc)
    today = (now - timedelta(hours=8)).date()
    nfl_season = now.year if now.month >= 8 else now.year - 1
    nba_season = now.year + 1 if now.month >= 9 else now.year

    nfl_teams, nfl_next = nfl_games(rows(NFL_GAMES), nfl_season, str(today))
    weekly = rows(NFL_PLAYERS.format(nfl_season))
    nfl_players = players(weekly, "player_display_name", "player_id",
        lambda r: TEAMS.get(r["team"], r["team"]), lambda r: int(r["week"]),
        [("passing_yards", "Passing yds", 50), ("rushing_yards", "Rushing yds", 15),
         ("receiving_yards", "Receiving yds", 15)])

    box = rows(NBA_BOX.format(nba_season))
    played = [r for r in box if r["season_type"] in ("2", "3", "5")
              and r["did_not_play"].lower() != "true" and r["minutes"]]
    nba_players = players(played, "athlete_display_name", "athlete_id",
        lambda r: r["team_display_name"], lambda r: r["game_date"],
        [("points", "Points", 8), ("rebounds", "Rebounds", 4), ("assists", "Assists", 3)])
    cutoff = str(today - timedelta(days=14))

    Path("trends.json").write_text(json.dumps({"updated": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "nfl": {"teams": nfl_teams, "upcoming": nfl_next,
                "players": recent(nfl_players, lambda p: p["last"] >= p["latest"] - 2)},
        "nba": {"teams": nba_games(box), "upcoming": nba_upcoming(today),
                "players": recent(nba_players, lambda p: p["last"] >= cutoff)}},
        separators=(",", ":")))
    print(f"NFL {len(nfl_teams)} teams, {len(nfl_next)} upcoming; NBA {len(nba_players)} teams")

if __name__ == "__main__":
    main()
