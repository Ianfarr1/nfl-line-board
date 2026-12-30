# NFL Line Board: setup (about 15 minutes, easiest on a computer)

1. Get a free API key at https://the-odds-api.com
2. Create a free account at https://github.com, then a new **public** repository. Tick "Add a README".
3. Add file > Upload files: `update.py`, `props.py` and `index.html`. Commit.
4. Add file > Create new file. Name it exactly `.github/workflows/update.yml`, paste in the contents of `update.yml`, commit.
5. Settings > Secrets and variables > Actions > New repository secret. Name `ODDS_API_KEY`, value: your key.
6. Settings > Pages > Source: **GitHub Actions**.
7. Actions tab > update > Run workflow. When it turns green, the run shows your page address. Add it to your phone's home screen.

## Good to know
- NFL lines update each morning and NBA lines around noon Pacific (3 credits each). Props pull Saturdays. In a month with many NFL games that can reach about 450 of the 500 free credits, so use manual runs sparingly (6 credits for both sports).
- Props are flagged when 4 or 5 of a player's last 5 games landed on one side of the median line. Stats come from nflverse. Games a player missed are skipped. Thursday and Friday games are not covered by the Saturday pull.
- The "closing line" is the last saved one, which can be hours before kickoff.
- Flags appear on the page. There are no push notifications.
- The page and line history are public. Your bet log stays in your browser. Never put the API key in a file.
- ESPN's feed is unofficial and can change. If FPI disappears, the page says so.
- GitHub may pause schedules after long inactivity (offseason). Re-enable under Actions.
