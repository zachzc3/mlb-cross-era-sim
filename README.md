# Cross-Era MLB Simulator

Pick any two major league team-seasons from 1876 to 2025 (say, the 1927 Yankees vs the 2001 Mariners, or the 1943 Homestead Grays vs the 1943 Yankees) and play them 10,000 times, as one game or a best-of-5 or best-of-7 series. The baseball companion to the [Cross-Era NFL Simulator](https://zachzc3.github.io/nfl-cross-era-sim/) and the [Cross-Era College Football Simulator](https://zachzc3.github.io/cfb-cross-era-sim/), with the same look.

Live: https://zachzc3.github.io/mlb-cross-era-sim/

> **The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at "www.retrosheet.org".**

## Tabs

- **Head to head** (`#sim/NYY-1927/SEA-2001/a/s7`): scoreboard, win odds, average runs, a histogram of the 10,000 run margins (or series results), a tale of the tape and the best team-seasons by Elo. Format (one game, best of 5, best of 7), home field (neutral or either team) and model (Elo, run ratings or a blend) can be switched. Every matchup has its own link.
- **Elo by team** (`#elo/NYY,BOS,LAD/1876-2025`): up to three franchises game by game, with each one's best (★) and worst (▼) Elo and its titles (◆) in the seasons shown; hover for each game.
- **Team history** (`#team/HG`): all-time and postseason records, pennants, titles and every season with its record, runs, offense and run-prevention ratings, Elo and finish.
- **Season** (`#season/NYY/1927`): every game with the pregame Elo win chance and the Elo change, plus that season's major league (or Negro Leagues) teams ranked by Elo, and a home run spray chart (1908 on): home runs by field zone for the team, its pitchers, or any of its leading hitters.
- **Managers** (`#managers/mackco01`): every major league and Negro Leagues manager with official record, pennants, titles, postseason record and Elo per season (the Elo their teams gained in the games they ran, per full season), season by season; a leaderboard ranked by wins, titles, Elo or win percentage. Season pages, team history and the tale of the tape name each team-season's managers.
- **Hitters** (`#hitters/ruthb101`): a career home run spray chart for every hitter with 10+ home runs in Retrosheet's play-by-play (3,873 of them), also by team or single season; official career totals, pulled / center / opposite-field shares, a season-by-season table, and a leaderboard ranked by home runs or by pull, center or opposite share. Season-page hitter charts link here.
- **Rivalries** (`#rivals/BOS/NYY`): any two franchises, every game between them: regular-season and postseason record, postseason series, runs, longest streaks, head-to-head wins season by season, both teams' Elo at the end of every season side by side (titles and postseason meetings marked), the biggest upsets, and each team's finish every year; plus how much each fan base sees the other as its rival (KnowRivalry survey), and a list of all 71 MLB rivalries in that survey.
- **Fan map** (`#fans`, `#fans/STL`): every US county coloured by the club estimated to have the most fans there (paler where it's close), or one club's share county by county, with a table of every club's estimated share of US fans, counties led and the signals behind it. A model, not a survey: see *Fan map* below.
- **Ballparks** (`#parks/DEN02`): a zoomable map of every park, for all time or one season, coloured by league, run factor or home edge; every park that hosted a major league or Negro Leagues home game, with its home record, home edge over Elo (home win share minus what Elo expected with no home field) and run factor (runs per game there ÷ the same teams' road games), season by season; a home run spray chart for each park, all time or one season; a park leaderboard; home-field advantage by season since 1876; and each franchise's home and road records for any span. Season pages and the tale of the tape show each team-season's home park and home/road split.
- **Postseason & World Series** (`#postseason`): every World Series (and the 1884–90 World's Series, the 1892 Championship Series and the Negro World Series), every pennant, champions ranked by Elo, and each franchise's postseason record.
- **Upsets** (`#upsets`): the 100 biggest upsets by the winner's pregame Elo chance, by team, span or postseason only, and the share of games won by the Elo underdog each season.

## Leagues covered

Every league MLB counts as major, except the National Association (1871–75): the National League from 1876, the American Association (1882–91), the Union Association (1884), the Players' League (1890), the American League from 1901, the Federal League (1914–15) and the Negro Leagues (1920–48, the seasons in the Lahman database). Negro Leagues clubs are rated in their own Elo pool. Their records count only the games Retrosheet has found so far: close to complete for 1933–48 and thin before (so 1920–32 seasons can't be picked in the simulator, which needs 20 games). The official records, from Seamheads via Lahman, are shown alongside.

## Data

| Source | Used for | License |
| --- | --- | --- |
| [Retrosheet](https://www.retrosheet.org) game logs (`gl1871_2025.zip`: regular season and postseason, updated Dec 7, 2025) | Dates, teams, leagues, scores, parks and managers of every major league game, 1876–2025 | Free to use with the notice above ([terms](https://www.retrosheet.org/notice.txt)) |
| Retrosheet play-by-play (`events/<year>eve.zip`, 1908–2025, regular season) | Field zone of each home run (the scorer's location code, e.g. `HR/F7LD`), batter, teams and park | Same as the game logs |
| [KnowRivalry](https://knowrivalry.com/league/mlb/) fan survey (Tyler & Cobbs; team pages saved Dec 2026) | Rivalry points each MLB fan base gives its rivals | CC BY-SA |
| Wikipedia articles on the 1884–1890 World's Series and the 1892 World Series (Boston–Cleveland), transcribed into `scripts/early_series.json` with the revision used | Date, teams, score and city of each of the 63 postseason games before 1903 (Retrosheet's game logs start postseason play in 1903); results match Lahman's series records | CC BY-SA |
| Retrosheet ballpark codes (`ballparks.zip`, `ballparks.csv`) | Park names, other names, cities | Same as the game logs |
| Wikipedia (API, `prop=coordinates`) | Park coordinates (city coordinates where a park has no article with coordinates) | CC BY-SA |
| [us-atlas](https://github.com/topojson/us-atlas) 3.0.1 and [world-atlas](https://github.com/topojson/world-atlas) 2.0.2, loaded from jsDelivr | Map outlines | ISC; US Census and Natural Earth data, public domain |
| Wikimedia pageviews API (`scripts/wiki_views.json`, from `scripts/fetch_wiki_views.py`) | Fan map: monthly English Wikipedia pageviews of each club's article, 2016–2025 | CC0 |
| US Census Bureau: county population estimates, July 2024 (`co-est2024-alldata.csv`) and where each county's residents were born (`scripts/county_births.json`: 2024 American Community Survey microdata by PUMA, split to counties by 2020 tract populations; built by `scripts/build_county_births.py` for the college football site) | Fan map: people per county, transplants | Public domain |
| Statistics Canada, 2021 Census (populations of 17 Canadian regions, rounded, in `scripts/build_fanmap.py`) | Fan map: Canadian fans, so the Blue Jays' following isn't all placed in the US | Open Government Licence – Canada |
| Retrosheet Negro Leagues game file (`negroleagues.zip`, `gameinfo.csv`) | Dates, teams and scores of Negro Leagues games (league and postseason games, not exhibitions), 1920–48 | Same |
| [Lahman Baseball Database](https://sabr.org/lahman-database/), version 2025 (`Teams.csv`, `SeriesPost.csv`, `TeamsFranchises.csv`, `Managers.csv`, `People.csv`, `Batting.csv`) | Franchise ids, team names by season, leagues, pennants, division titles, official records, postseason series, managers' records and names | CC BY-SA 3.0 (copyright SABR; Negro Leagues data from Seamheads) |

Elo and run ratings are computed here; no betting data is used. FiveThirtyEight's `mlb-elo` isn't needed. Because the Lahman data is CC BY-SA 3.0, the JSON files in this repository are shared under CC BY-SA 3.0 too. Baseball-Reference and MLB.com are used only to check numbers, never as data. Raw downloads live in `raw/` (git-ignored).

**2026:** Retrosheet hadn't published the 2026 season when this was built (its 2025 files came out on December 7, 2025), and no other licensed open source has 2026 games. When `gl2026.zip` appears, download the new `gl1871_2026.zip`, set `LAST = 2026` in `scripts/build.py`, rebuild, and bump `DATA_V`. Lahman's 2026 version (usually out in January) adds the 2026 names, pennants and series.

```
mkdir raw
curl -L -o raw/gl1871_2025.zip https://www.retrosheet.org/gamelogs/gl1871_2025.zip
curl -L -o raw/negroleagues.zip https://www.retrosheet.org/downloads/negroleagues.zip
curl -L -o raw/ballparks.zip https://www.retrosheet.org/ballparks.zip
# Lahman CSVs: download Teams.csv, SeriesPost.csv, TeamsFranchises.csv, Managers.csv and People.csv from https://sabr.org/lahman-database/ into raw/lahman/
# play-by-play for the spray charts: every regular season 1908-2025, one request at a time, zips left as they are
for y in $(seq 1908 2025); do curl -s -o raw/events/${y}eve.zip https://www.retrosheet.org/events/${y}eve.zip; sleep 1; done
# unzip gl1871_2025.zip into raw/gl1871_2025/, negroleagues.zip into raw/negroleagues/ and ballparks.zip into raw/ballparks/
python -I scripts/build.py raw .
# only when parks change: look up coordinates on Wikipedia (writes scripts/park_coords.json), then build again
python -I scripts/geo.py . raw/wiki
# fan map (after build.py): Wikipedia pageviews (one request at a time), Census county populations and county shapes, then the model
python -I scripts/fetch_wiki_views.py scripts/wiki_titles.json scripts/wiki_views.json
curl -L -o raw/census/co-est2024-alldata.csv https://www2.census.gov/programs-surveys/popest/datasets/2020-2024/counties/totals/co-est2024-alldata.csv
curl -L -o raw/census/counties-10m.json https://cdn.jsdelivr.net/npm/us-atlas@3.0.1/counties-10m.json
python -I scripts/build_fanmap.py . raw scripts/wiki_views.json scripts/county_births.json
# rivalry survey: save the MLB league page and the 30 team pages from knowrivalry.com into raw/knowrivalry/ (one request at a time)
```

`scripts/build.py` writes `seasons.json` (every team-season), `teams/<franchise>.json` (every game of one franchise: date, opponent, home/away/neutral, score, postseason round, Elo before and after, pregame win chance), `champions.json`, `series.json` (every postseason series), `upsets.json` (each season's 100 biggest upsets and every postseason game), `teams.json`, `parks.json` (every park: home record, home edge, run factor and each season's home team, games, record, runs and run factor), `hfa.json` (home win share, Elo expectation and runs by season), `managers.json` (every manager's stints: franchise, season, official W–L, Elo over the games managed, pennant and title credit) and `meta.json`. `scripts/franchises.py` holds colours and league names. `scripts/park_coords.json` holds each park's coordinates and the Wikipedia article they came from (`scripts/geo.py` makes it; its `MANUAL` list fixes parks the search gets wrong). After changing any `.json` file, bump `DATA_V` near the top of `index.html`.

## How the ratings are built

- **Elo**: every NL team starts at 1500 in 1876, and each new major league starts its first clubs at 1500 (Negro Leagues in their own pool from 1920); a club joining an existing league starts at 1470. K = 4 with a margin-of-victory multiplier, 28 Elo of home field, and a third of the way back to 1500 each offseason. Seasons with fewer than 158 games per team get K × 158 / games (up to 4×), so a 60-game season moves ratings about as much as a full one. K, home field and that scaling were chosen by log loss over every game. Postseason games count. A home team playing fewer than five games at a park in a season (Tokyo, London, Monterrey…) is treated as neutral.
- **Park factors**: each park-season's run factor is runs per game there ÷ the same home teams' road runs per game, pooled over the season before and after and shrunk toward 1 by 150 games.
- **Run ratings**: per league and season (all of MLB together from 1997, when interleague play began), a Poisson fit of runs = neutral-park league average × home factor × park factor × offense × opponent's run prevention, with a 12-game prior at league average. So ratings are park-neutral: the 2000 Rockies' offense comes out average, not +1 run a game. Offense and run prevention are shown as runs per game better than an average team.
- **Spray charts**: zones are what Retrosheet's scorers recorded (so some old ones may surprise: Hack Wilson's are mostly to right field): seven wedges from the left-field line to the right-field line, not landing spots or distances (exact batted-ball coordinates exist only in Statcast, which this site doesn't use). About 92% of home runs since 1908 have a zone: nearly all from 1990 on and in the 1910s–20s, 68–85% in the 1930s–80s, and some seasons much less. Each chart says how many of its home runs it covers. Negro Leagues seasons have no play-by-play here. Pull share uses the batting hand in Lahman's `People.csv`; switch hitters get none, since the data doesn't say which side they batted from. Official career home runs are Lahman's, every league except the 1871–75 National Association, Negro Leagues included.
- **Ballparks**: regular-season home games only, neutral sites left out. A team-season's home park is the park where it played most home games. Negro Leagues home games were often at rented or shared parks, so their home edge is rougher.
- **Managers**: records are Lahman's official ones. Elo change and postseason record come from the manager named in Retrosheet's log of each game; for the Negro Leagues, which have no game-by-game manager, a season counts only when one manager ran the team all year. Pennants and titles go to the manager of the team's last game.
- **Fan map** (`scripts/build_fanmap.py`, writes `fanmap.json` and `counties.json`): built the same way as the [college football site's](https://zachzc3.github.io/cfb-cross-era-sim/) fan map. **Size:** each club's popularity index is a weighted geometric mean of three signals against the average club: Wikipedia pageviews of its article (the median year of 2016–2025, so a World Series or a scandal doesn't swing it; the Athletics' 2016–19, before the relocation news; counted double), its median season home crowd from the game logs (2015–2025 without 2020; counted double) and its October points (postseason appearances, pennants and titles in every season, a third for seasons in another city; counted half). Its share of fans is that index to the power 1.5. **Spread:** a local base around its park (most-used home park of 2015–24, so Oakland and St. Petersburg), thinning as 1 / (1 + (miles / 100)^3.5), the 100 miles growing with the club's size (and 1.6× for the Braves and Cubs, national cable superstation teams for decades), 15% of it packed within about 8 miles of the park, 0.6× across a state line except near the park (none within 40 miles, fading by 100) and 0.3× across the Canadian border; plus a national following, 10–40% of a club's fans (more when its Wikipedia interest outruns its crowds, capped by its October history), thinning far more slowly. Canada is modeled as 17 regions so the Blue Jays' fans aren't all placed in upstate New York (they hold most of Canada; it isn't drawn). **Transplants:** 60% of people born in another state keep that state's fan mix; people born abroad take up the local mix; others follow the same rules as the college football map. Each county's fans split in proportion to every club's fans living there. The settings were checked, not fitted, against 74 counties where the [New York Times' 2014 map](https://www.nytimes.com/interactive/2014/04/23/upshot/24-upshot-baseball.html) (Facebook likes), Matt Sorenson's [follower map](https://public.tableau.com/app/profile/matt.sorenson/viz/MLBFollowerMap/MLBMap) and [Vivid Seats' county map](https://www.vividseats.com/blog/most-popular-mlb-teams-by-county) agree on the leader; none of them is an input. 67 match. The misses are the smaller club of a shared market (the Mets in Queens, the Angels in Orange County, where the model gives the bigger club the lead), Des Moines (Cubs), Boise and Anchorage (Mariners, where the model has the Dodgers), New Orleans (Braves) and Fresno (Giants). The map colours a few clubs in a secondary colour so neighbours differ.
- **Simulation**: each side's expected runs are the average scoring level of the two seasons × its offense × the other side's run prevention, with the home team scoring 1.7% more and the visitor 1.7% fewer (fitted). A game at a team's home park is played at that park's run factor for the season (both sides); a neutral game at an average park. The Elo model splits the same total so that the Pythagorean formula (Pythagenpat exponent) gives the Elo win chance; Blend takes the geometric mean. Runs are drawn from a negative binomial with dispersion 4.4 (fitted to every game since 1950); ties go to extra innings one inning at a time. Series are played 2–3–2 or 2–2–1.

**Caveat:** every rating measures a team against its own league that season, so comparing eras assumes the average team stayed equally good. Negro Leagues clubs never played the majors in league games, so their ratings and MLB's sit on separate scales.

## Next steps

1. **Managerial trees**: who played for or coached under whom, from Wikipedia.
2. **More on ballparks**: a choice of any historic park for a neutral-site game, and exact coordinates for the ~40 old parks now placed at their city.
3. **Draft**: every pick from Wikipedia's yearly MLB draft articles (1965 on).
4. **Players**: team-season leaders and star power from Lahman's batting and pitching tables, and starting pitchers from the game logs, so a simulated game could use the probable starters.
5. **Schedules**: strength of schedule from opponents' Elo; divisional standings by season.
6. **Team twins**: the most similar team-seasons from other eras.
7. **What-ifs**: replay any postseason with today's 12-team format, or old seasons with a wild card.
8. **More Negro Leagues**: the 1949–50 seasons SABR now counts, and more games as Retrosheet finds them; the National Association (1871–75) as an optional league.
9. **2026**: rebuild when Retrosheet publishes the 2026 season.

Not affiliated with Major League Baseball.
