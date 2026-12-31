# NFL Line Board: setup (about 15 minutes, easiest on a computer)

1. Get a free API key at https://the-odds-api.com
2. Create a free account at https://github.com, then a new **public** repository. Tick "Add a README".
3. Add file > Upload files: `update.py`, `props.py` and `index.html`. Commit.
4. Add file > Create new file. Name it exactly `.github/workflows/update.yml`, paste in the contents of `update.yml`, commit.
5. Settings > Secrets and variables > Actions > New repository secret. Name `ODDS_API_KEY`, value: your key.
6. Settings > Pages > Source: **GitHub Actions**.
7. Actions tab > update > Run workflow. When it turns green, the run shows your page address. Add it to your phone's home screen.

## Good to know
- Nothing updates on its own. Go to Actions > update > Run workflow. Both sports cost 6 credits, one sport 3, NFL props about 3 per game, NBA props 3.
- Props are flagged when 4 or 5 of a player's last 5 games landed on one side of the median line. Stats come from nflverse. Games a player missed are skipped.
- The "closing line" is the last saved one, which can be hours before kickoff.
- Flags appear on the page. There are no push notifications.
- The page and line history are public. Your bet log stays in your browser. Never put the API key in a file.
- ESPN's feed is unofficial and can change. If FPI disappears, the page says so.
- Line movement and closing line value only reflect the times you ran it. Run it shortly before games you bet.
- NBA props are manual only, to protect your free credits. Actions > update > Run workflow, set lines to `none`, and type a team name. Each pull is 3 credits for that team's next game. Upload `nba_props.py` alongside `props.py`.

## Trends (no odds, free)
Upload `trends.py`. The site now shows last-5 trends. The Update trends button, or a run with lines set to `none`, uses no API credits. NFL spread and total records use nflverse's historical lines. NBA shows results only.
