"""Stand-in rows for a season Retrosheet has published but the Lahman database hasn't yet.

python -I scripts/fill_lahman.py raw 2026        (after downloading raw/, before build.py)

Retrosheet's game logs for a season come out in the autumn, Lahman's version in January. Until then this adds that
season to raw/lahman/{Teams,SeriesPost,Managers,People,Batting}.csv, worked out from Retrosheet's files:
  Teams       last season's name, league and division; record, runs and home runs from the game logs; division winners by
              record; pennants and titles from the postseason logs
  SeriesPost  every postseason series, numbered the way Lahman does (1 = the top seed's side of the bracket)
  Managers    who managed each game; a substitute who filled in between two games of the same manager doesn't get a line,
              as in the official records
  People      new managers and players (names and batting side from the play-by-play rosters)
  Batting     each player's home runs, from the play-by-play
A table that already has the season is left alone, so once Lahman's own version is downloaded this does nothing.
"""
import csv
import io
import os
import re
import sys
import zipfile
from collections import Counter, defaultdict

raw, Y = sys.argv[1], int(sys.argv[2])
LDIR = os.path.join(raw, 'lahman')
GL = os.path.join(raw, f'gl1871_{Y}')
HR_RE = re.compile(r'^HR?(\d+)?(?=[/.+#!?]|$)')


def read(name):
    with open(os.path.join(LDIR, name), encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def append(name, fields, rows):
    p = os.path.join(LDIR, name)
    end = open(p, 'rb').read()[-1:]
    buf = io.StringIO()
    if end not in (b'\n', b'\r'):
        buf.write('\n')
    w = csv.DictWriter(buf, fields, restval='', lineterminator='\n')
    w.writerows(rows)
    with open(p, 'a', encoding='utf-8', newline='') as f:
        f.write(buf.getvalue())
    print(f'{name}: {len(rows)} rows added for {Y}')


def logs(name, po=False):
    rows = [r for r in csv.reader(open(os.path.join(GL, name), encoding='latin1')) if r[0].startswith(str(Y))]
    return sorted(rows, key=lambda r: (r[0], r[1]))


tf, teams = read('Teams.csv')
if any(r['yearID'] == str(Y) for r in teams):
    sys.exit(f'Lahman already has {Y}: nothing to fill')
last = {r['teamIDretro']: r for r in teams if r['yearID'] == str(Y - 1)}
games = logs(f'gl{Y}.txt')
post = [(k, r) for k, f in (('WC', 'glwc.txt'), ('DS', 'gldv.txt'), ('CS', 'gllc.txt'), ('WS', 'glws.txt')) for r in logs(f)]
new = {r[i] for r in games for i in (3, 6)} - set(last)
if new:
    sys.exit(f'no {Y - 1} team for Retrosheet codes {new}: a club moved or changed its code; add it by hand')

# ---- teams
rec = defaultdict(Counter)
for r in games:
    v, h, vs, hs = r[3], r[6], int(r[9]), int(r[10])
    for t, mine, theirs, hr, hra, home in ((v, vs, hs, r[25], r[53], 0), (h, hs, vs, r[53], r[25], 1)):
        rec[t].update(G=1, Ghome=home, W=int(mine > theirs), L=int(mine < theirs), R=mine, RA=theirs, HR=int(hr), HRA=int(hra))
pct = lambda t: rec[t]['W'] / (rec[t]['W'] + rec[t]['L'])
div = defaultdict(list)
for t in rec:
    div[(last[t]['lgID'], last[t]['divID'])].append(t)
rank = {}
for k, ts in div.items():
    ts.sort(key=lambda t: -pct(t))
    if len(ts) > 1 and pct(ts[0]) == pct(ts[1]):
        print('CHECK: tie for first in', k, ts[:2], '- the tiebreaker is not worked out here')
    rank.update({t: i + 1 for i, t in enumerate(ts)})

# ---- postseason series: the home team of the first game is the higher seed
series = defaultdict(list)
for k, r in post:
    series[(k, frozenset((r[3], r[6])))].append(r)
sp, champ, pen = [], None, set()
seed1 = {}
for lg in ('AL', 'NL'):
    seed1[lg] = max((t for t in rec if last[t]['lgID'] == lg and rank[t] == 1), key=pct)
for (k, pair), gs in series.items():
    w = Counter(r[3] if int(r[9]) > int(r[10]) else r[6] for r in gs)
    (a, na), nb = w.most_common(1)[0], len(gs) - w.most_common(1)[0][1]
    b = next(iter(pair - {a}))
    need = {'WC': 2, 'DS': 3, 'CS': 4, 'WS': 4}[k]
    if na != need:
        sys.exit(f'{k} {sorted(pair)}: {na}-{nb} is not a finished series')
    host, lg = gs[0][6], last[a]['lgID']
    if k == 'WS':
        rd, champ = 'WS', a
        pen |= pair
    elif k == 'CS':
        rd = lg + 'CS'
    elif k == 'DS':
        rd = f"{lg}DS{1 if host == seed1[lg] else 2}"
    else:
        rd = f"{lg}WC{1 if rank[host] == 1 else 2}"
    sp.append(dict(yearID=Y, round=rd, teamIDwinner=last[a]['teamID'], lgIDwinner=last[a]['lgID'],
                   teamIDloser=last[b]['teamID'], lgIDloser=last[b]['lgID'], wins=na, losses=nb, ties=0))
sp.sort(key=lambda r: r['round'])
if len({r['round'] for r in sp}) != 11:
    sys.exit(f"expected 11 different series, got {[r['round'] for r in sp]}")
inpo = {t for _, p in series for t in p}
yn = lambda x: 'Y' if x else 'N'
rows = []
for t, c in rec.items():
    L = last[t]
    rows.append({**{k: L[k] for k in ('lgID', 'teamID', 'franchID', 'divID', 'name', 'park', 'teamIDBR', 'teamIDlahman45', 'teamIDretro')},
                 'yearID': Y, 'Rank': rank[t], **{k: c[k] for k in ('G', 'Ghome', 'W', 'L', 'R', 'RA', 'HR', 'HRA')},
                 'DivWin': yn(rank[t] == 1), 'WCWin': yn(t in inpo and rank[t] > 1), 'LgWin': yn(t in pen), 'WSWin': yn(t == champ)})
rows.sort(key=lambda r: (r['lgID'], r['teamID']))

# ---- play-by-play: rosters, who played, home runs
pf, people = read('People.csv')
ids, known = {r['playerID'] for r in people}, {r['retroID']: r['playerID'] for r in people if r['retroID']}
roster, hr, team_of = {}, Counter(), {}
zf = zipfile.ZipFile(os.path.join(raw, 'events', f'{Y}eve.zip'))
for nm in zf.namelist():
    txt = zf.read(nm).decode('latin1').splitlines()
    if nm.upper().endswith('.ROS'):
        for x in csv.reader(txt):
            if x:
                roster[x[0]] = (x[2], x[1], x[3])
    elif nm.upper().endswith(('.EVA', '.EVN')):
        side = {}
        for line in txt:
            x = line.split(',')
            if x[0] == 'info' and x[1] in ('visteam', 'hometeam'):
                side['0' if x[1] == 'visteam' else '1'] = x[2]
            elif x[0] in ('start', 'sub'):
                hr[(x[1], side[x[3]])] += 0
            elif x[0] == 'play' and HR_RE.match(x[6].split('.')[0]):
                hr[(x[3], side[x[2]])] += 1

# ---- managers
order = defaultdict(list)
names = {}
for r in games:
    for t, i, won, lost in ((r[3], 89, int(r[9]) > int(r[10]), int(r[9]) < int(r[10])), (r[6], 91, int(r[10]) > int(r[9]), int(r[10]) < int(r[9]))):
        order[t].append([r[i], won, lost])
        names[r[i]] = r[i + 1]
mrows, padd = [], {}


def manager_id(rid):
    """Lahman's id: five letters of the surname, two of the first name, 99 for someone who never played"""
    if rid in known:
        return known[rid]
    first, sur = names[rid].split(' ', 1)
    if sur.lower() in {p['nameLast'].lower() for p in people if p['nameFirst'].lower() == first.lower() and not p['retroID']}:
        print('CHECK: a', names[rid], 'without a Retrosheet id is already in People.csv')
    pid = re.sub('[^a-z]', '', sur.lower())[:5] + re.sub('[^a-z]', '', first.lower())[:2] + '99'
    if pid in ids:
        sys.exit(f'{pid} is taken: choose an id for {names[rid]} by hand')
    ids.add(pid)
    known[rid] = pid
    padd[rid] = dict(playerID=pid, nameFirst=first, nameLast=sur, retroID=rid)
    print('new manager', pid, names[rid])
    return pid


for t, gs in order.items():
    seq = [g[0] for g in gs]
    for i, m in enumerate(seq):       # a substitute between two games of the same manager
        before = next((x for x in reversed(seq[:i]) if x != m), None)
        after = next((x for x in seq[i + 1:] if x != m), None)
        if before and before == after and seq.count(m) <= 10:
            print(f'{t}: game {i + 1} under {names[m]} credited to {names[before]}')
            gs[i][0] = before
    tot = {}
    for m, won, lost in gs:
        c = tot.setdefault(m, Counter())
        c.update(G=1, W=int(won), L=int(lost))
    for i, (m, c) in enumerate(tot.items()):
        mrows.append(dict(playerID=manager_id(m), yearID=Y, teamID=last[t]['teamID'], lgID=last[t]['lgID'], inseason=i + 1,
                          G=c['G'], W=c['W'], L=c['L'], rank=rank[t], plyrMgr='N'))
mrows.sort(key=lambda r: (r['teamID'], r['inseason']))

for rid in sorted({p for p, _ in hr} - set(known)):
    first, sur, bats = roster[rid]
    known[rid] = rid                  # a player new this season: his Retrosheet id stands in for Lahman's
    padd[rid] = dict(playerID=rid, nameFirst=first, nameLast=sur, bats=bats, retroID=rid)
stint = Counter()
brows = []
for (rid, t), n in hr.items():
    stint[rid] += 1
    brows.append(dict(playerID=known[rid], yearID=Y, stint=stint[rid], teamID=last[t]['teamID'], lgID=last[t]['lgID'], HR=n))
team_hr = Counter()
for (rid, t), n in hr.items():
    team_hr[t] += n
off = {t: (rec[t]['HR'], team_hr[t]) for t in rec if rec[t]['HR'] != team_hr[t]}
print('home runs: game logs', sum(c['HR'] for c in rec.values()), 'play-by-play', sum(hr.values()), 'differences', off or 'none')

sf, _ = read('SeriesPost.csv')
mf, _ = read('Managers.csv')
bf, _ = read('Batting.csv')
append('Teams.csv', tf, rows)
append('SeriesPost.csv', sf, sp)
append('Managers.csv', mf, mrows)
append('People.csv', pf, list(padd.values()))
append('Batting.csv', bf, brows)
for r in sp:
    print(r['round'], r['teamIDwinner'], r['teamIDloser'], f"{r['wins']}-{r['losses']}")
