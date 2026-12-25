"""Build the site's JSON from Retrosheet game logs and the Lahman Baseball Database.

python -I scripts/build.py raw .

raw/gl1871_2026/*.txt         Retrosheet game logs (regular season gl1876-gl2026, postseason glwc/gldv/gllc/glws)
raw/negroleagues/gameinfo.csv Retrosheet Negro Leagues game file
raw/ballparks/ballparks.csv   Retrosheet ballpark codes
raw/lahman/Teams.csv, SeriesPost.csv, TeamsFranchises.csv, Managers.csv, People.csv   Lahman Baseball Database 2025 (CC BY-SA 3.0)
(2026 rows from scripts/fill_lahman.py until Lahman's 2026 version is out)

The information used here was obtained free of charge from and is copyrighted by Retrosheet.
Interested parties may contact Retrosheet at "www.retrosheet.org".

Only dates, teams, scores and leagues are read from the games. Elo and run ratings are computed here.
"""
import csv
import zipfile
import re
import glob
import json
import math
import os
import shutil
import sys
from collections import Counter, defaultdict

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from franchises import ACTIVE, LEAGUES, MLB_LEAGUES, NEGRO_COLOURS, ROUND_ORDER, ROUNDS, SHORT  # noqa: E402

FIRST, LAST = 1876, 2026
NEL_FIRST, NEL_LAST = 1920, 1948
K = 4.0             # Elo K for a 154/162-game season; shorter seasons get a larger K (see k_scale)
HFA = 28.0          # Elo points of home field
REGRESS = 1 / 3     # share of the gap to 1500 closed each offseason
MEAN = 1500.0
NEW_TEAM = 1470.0   # a team joining an existing league
PO_FILES = {'glwc': 'w', 'gldv': 'd', 'gllc': 'l', 'glws': 's'}
NEL_TYPES = {'regular': '', 'championship': 's', 'lcs': 'l', 'divisionseries': 'd', 'playoff': 'd'}


def read_lahman(raw):
    rd = lambda f: list(csv.DictReader(open(os.path.join(raw, 'lahman', f), encoding='utf-8-sig')))
    teams = [r for r in rd('Teams.csv') if r['lgID'] != 'NA']
    return teams, rd('SeriesPost.csv'), {r['franchID']: r for r in rd('TeamsFranchises.csv')}


def load(raw, by_retro):
    """Every game as a dict; teams are Lahman franchIDs."""
    games = []
    gl = os.path.join(raw, f'gl1871_{LAST}')
    files = [(f, '') for f in sorted(glob.glob(os.path.join(gl, 'gl[12]*.txt')))]
    files += [(os.path.join(gl, k + '.txt'), v) for k, v in PO_FILES.items()]
    for f, po in files:
        for row in csv.reader(open(f, encoding='latin1')):
            s = int(row[0][:4])
            if s < FIRST or s > LAST:
                continue
            v, h = by_retro[(s, row[3])], by_retro[(s, row[6])]
            games.append(dict(season=s, date=row[0], n=row[1], home=h['franchID'], away=v['franchID'],
                              hlg=row[7], alg=row[4], hs=int(row[10]), as_=int(row[9]), park=row[16], po=po, neutral=0,
                              hm=row[91], am=row[89]))  # managers' Retrosheet ids
    skipped = Counter()
    for g in csv.DictReader(open(os.path.join(raw, 'negroleagues', 'gameinfo.csv'), encoding='utf8')):
        s = int(g['season'])
        if g['gametype'] not in NEL_TYPES or not (NEL_FIRST <= s <= NEL_LAST):
            continue
        v, h = by_retro.get((s, g['visteam'])), by_retro.get((s, g['hometeam']))
        if not v or not h or g['vruns'] == '' or g['hruns'] == '':
            skipped['not major league' if not v or not h else 'no score'] += 1
            continue
        games.append(dict(season=s, date=g['date'], n=g['number'], home=h['franchID'], away=v['franchID'],
                          hlg=h['lgID'], alg=v['lgID'], hs=int(g['hruns']), as_=int(g['vruns']), park=g['site'],
                          po=NEL_TYPES[g['gametype']], neutral=0))
    print('Negro Leagues games skipped:', dict(skipped))
    # a home team playing fewer than 5 games of a season at a park: neutral site (Tokyo, London, Monterrey...)
    use = Counter((g['season'], g['home'], g['park']) for g in games if not g['po'])
    for g in games:
        if not g['po'] and use[(g['season'], g['home'], g['park'])] < 5 and g['season'] >= 1900 and g['hlg'] in MLB_LEAGUES:
            g['neutral'] = 1
    games.sort(key=lambda g: (g['date'], g['n'], g['home']))
    return games


def early_series(games, by_fid):
    """Postseason games before 1903 (1884-90 World's Series, 1892 Championship Series) from scripts/early_series.json
    (transcribed from Wikipedia, CC BY-SA). A game in a team's own city is a home game at its main park that season;
    the many games on the road show are neutral."""
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'early_series.json')
    if not os.path.exists(f):
        return []
    main_park = Counter((g['season'], g['home'], g['park']) for g in games if not g['po'])
    best = {}
    for (y, t, pk), n in main_park.items():
        if n > best.get((y, t), ('', 0))[1]:
            best[(y, t)] = (pk, n)
    # manager of each club at season's end (Lahman), as a Retrosheet id like the game logs carry
    raw = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'raw', 'lahman')
    retro = {r['playerID']: r['retroID'] for r in csv.DictReader(open(os.path.join(raw, 'People.csv'), encoding='utf-8-sig'))}
    mgr = {}
    for r in sorted(csv.DictReader(open(os.path.join(raw, 'Managers.csv'), encoding='utf-8-sig')), key=lambda r: int(r['inseason'])):
        mgr[(int(r['yearID']), r['teamID'])] = retro.get(r['playerID'], '')
    out = []
    for y, gs in json.load(open(f, encoding='utf8'))['games'].items():
        y = int(y)
        for i, (d, t1, r1, t2, r2, city) in enumerate(gs):
            L1, L2 = by_fid[(t1, y)], by_fid[(t2, y)]
            home = [t for t, L in ((t1, L1), (t2, L2)) if L['name'].startswith(city)]
            if home:
                h, a = (t1, t2) if home[0] == t1 else (t2, t1)
                hs, as_ = (r1, r2) if h == t1 else (r2, r1)
                neutral, park = 0, best[(y, h)][0]
            else:
                h, a, hs, as_, neutral, park = t1, t2, r1, r2, 1, ''
            out.append(dict(season=y, date=str(d), n=str(i), home=h, away=a, hlg=by_fid[(h, y)]['lgID'],
                            alg=by_fid[(a, y)]['lgID'], hs=hs, as_=as_, park=park, po='l' if y == 1892 else 's',
                            neutral=neutral, hm=mgr.get((y, by_fid[(h, y)]['teamID']), ''), am=mgr.get((y, by_fid[(a, y)]['teamID']), '')))
    print(f'{len(out)} pre-1903 postseason games added')
    return out


def pool(lg):
    return 'mlb' if lg in MLB_LEAGUES else 'nel'


def k_scale(games):
    """Games per team per league-season -> K multiplier (158 / games, at most 4), so a short season moves ratings
    about as much over a year as a full one. Fitted by log loss, as were K and home field."""
    cnt = Counter()
    teams = defaultdict(set)
    for g in games:
        if g['po']:
            continue
        for t, lg in ((g['home'], g['hlg']), (g['away'], g['alg'])):
            cnt[(g['season'], lg)] += 1
            teams[(g['season'], lg)].add(t)
    return {k: min(4.0, max(1.0, 158 / (cnt[k] / len(teams[k])))) for k in cnt}


def run_elo(games, K=K, HFA=HFA, REGRESS=REGRESS, NEW_TEAM=NEW_TEAM, mov=True, ks=None):
    elo, last_season, lg_first = {}, {}, {}
    for g in games:
        lg_first.setdefault(g['hlg'], g['season'])
        lg_first.setdefault(g['alg'], g['season'])
    for g in games:
        s = g['season']
        for t, lg in ((g['home'], g['hlg']), (g['away'], g['alg'])):
            if t not in elo:
                elo[t] = MEAN if s == lg_first[lg] or (pool(lg) == 'nel' and s <= NEL_FIRST + 1) else NEW_TEAM
            elif last_season[t] != s:
                elo[t] = elo[t] + (MEAN - elo[t]) * REGRESS * min(3, s - last_season[t])
            last_season[t] = s
        h, a = elo[g['home']], elo[g['away']]
        hfa = 0 if g['neutral'] else HFA
        p = 1 / (1 + 10 ** (-(h - a + hfa) / 400))
        m = g['hs'] - g['as_']
        res = 1.0 if m > 0 else 0.0 if m < 0 else 0.5
        if m == 0 or not mov:
            mult = 1.0
        else:
            wdiff = (h + hfa - a) if m > 0 else (a - h - hfa)
            mult = math.log(abs(m) + 1) * 2.2 / (wdiff * 0.001 + 2.2) / 1.25   # ~1 for a typical baseball margin
        k = K * (ks.get((s, g['hlg']), 1.0) if ks else 1.0)
        d = k * mult * (res - p)
        g.update(hpre=h, apre=a, prob=p, hpost=h + d, apost=a - d)
        elo[g['home']], elo[g['away']] = h + d, a - d


def park_factors(games):
    """Run factor of every park-season: runs per game there / runs per game in the same home teams' road games,
    pooled over the season before and after and shrunk toward 1 by 150 games. Stored on each game as g['pf']
    (neutral sites 1). Returns {(team, season): games-weighted factor of its home games}."""
    road = defaultdict(lambda: [0, 0])
    home = defaultdict(lambda: [0, 0])
    for g in games:
        if g['po'] or g['neutral']:
            continue
        road[(g['away'], g['season'])][0] += 1
        road[(g['away'], g['season'])][1] += g['hs'] + g['as_']
    for g in games:
        if g['po'] or g['neutral']:
            continue
        rd = road[(g['home'], g['season'])]
        if rd[0] < 10:
            continue
        h = home[(g['park'], g['season'])]
        h[0] += g['hs'] + g['as_']
        h[1] += rd[1] / rd[0]          # expected runs in this game at an average park
    pf = {}
    for (park, s) in home:
        num = sum(home[(park, y)][0] for y in (s - 1, s, s + 1) if (park, y) in home)
        den = sum(home[(park, y)][1] for y in (s - 1, s, s + 1) if (park, y) in home)
        pf[(park, s)] = (num, den)
    cnt = Counter((g['park'], g['season']) for g in games if not g['po'] and not g['neutral'])
    out = {}
    for (park, s), (num, den) in pf.items():
        n = sum(cnt.get((park, y), 0) for y in (s - 1, s, s + 1))
        raw = num / den
        out[(park, s)] = 1 + (raw - 1) * n / (n + 150)
    tpf = defaultdict(lambda: [0, 0.0])
    for g in games:
        g['pf'] = 1.0 if g['neutral'] else out.get((g['park'], g['season']), 1.0)
        if not g['po'] and not g['neutral']:
            x = tpf[(g['home'], g['season'])]
            x[0] += 1
            x[1] += g['pf']
    return {k: v[1] / v[0] for k, v in tpf.items()}


def run_ratings(games):
    """Per season and league: runs = mu * home * park * off(team) * def(opp), park from park_factors, a Poisson fit with a prior of
    12 games at the league average. Leagues are fitted apart before 1997 (no interleague play) and
    together after. Returns {(season, group): {mu, hfa, off, deff}} and group of each team-season."""
    by = defaultdict(list)
    grp = {}
    for g in games:
        if g['po']:
            continue
        s = g['season']
        if pool(g['hlg']) == 'nel':
            key = (s, 'NEL')
        elif s >= 1997:
            key = (s, 'MLB')
        elif g['hlg'] == g['alg']:
            key = (s, g['hlg'])
        else:
            continue
        by[key].append(g)
        grp[(g['home'], s)] = key
        grp[(g['away'], s)] = key
    out = {}
    PRIOR = 12.0
    for key, gs in by.items():
        teams = sorted({t for g in gs for t in (g['home'], g['away'])})
        ix = {t: i for i, t in enumerate(teams)}
        n = len(teams)
        sc = np.array([[ix[g['home']], ix[g['away']], g['hs'], g['as_'], 0 if g['neutral'] else 1, g.get('pf', 1.0)] for g in gs], dtype=float)
        hi, ai, hs, as_, hm, pf = sc[:, 0].astype(int), sc[:, 1].astype(int), sc[:, 2], sc[:, 3], sc[:, 4], sc[:, 5]
        mu = (hs.sum() + as_.sum()) / (2 * pf.sum())   # runs per team-game in a neutral park
        off, de, hf = np.ones(n), np.ones(n), 1.0
        for _ in range(60):
            hmul = np.where(hm == 1, math.sqrt(hf), 1.0) * pf
            amul = np.where(hm == 1, 1 / math.sqrt(hf), 1.0) * pf
            eh = mu * hmul * off[hi] * de[ai]   # expected home runs
            ea = mu * amul * off[ai] * de[hi]
            # offense
            num = np.bincount(hi, hs, n) + np.bincount(ai, as_, n) + PRIOR * mu
            den = np.bincount(hi, eh / off[hi], n) + np.bincount(ai, ea / off[ai], n) + PRIOR * mu
            off = num / den
            eh = mu * hmul * off[hi] * de[ai]
            ea = mu * amul * off[ai] * de[hi]
            num = np.bincount(ai, hs, n) + np.bincount(hi, as_, n) + PRIOR * mu
            den = np.bincount(ai, eh / de[ai], n) + np.bincount(hi, ea / de[hi], n) + PRIOR * mu
            de = num / den
            eh = mu * hmul * off[hi] * de[ai]
            ea = mu * amul * off[ai] * de[hi]
            m = hm == 1
            if m.sum() > 50:
                r = (hs[m].sum() / eh[m].sum()) / (as_[m].sum() / ea[m].sum())
                hf *= math.sqrt(r)
        out[key] = dict(mu=mu, hfa=hf, off={t: off[ix[t]] for t in teams}, deff={t: de[ix[t]] for t in teams})
    return out, grp


def main(raw, out):
    lteams, series, franch = read_lahman(raw)
    by_retro = {(int(r['yearID']), r['teamIDretro']): r for r in lteams}
    by_fid = {(r['franchID'], int(r['yearID'])): r for r in lteams}
    games = load(raw, by_retro)
    games += early_series(games, by_fid)
    games.sort(key=lambda g: (g['date'], g['n'], g['home']))
    ks = k_scale(games)
    run_elo(games, ks=ks)
    team_pf = park_factors(games)
    rr, grp = run_ratings(games)

    # fitted constants, from games since 1950
    mod = [g for g in games if g['season'] >= 1950 and not g['po']]
    hw = sum(g['hs'] > g['as_'] for g in mod) / sum(g['hs'] != g['as_'] for g in mod)
    # negative binomial dispersion of a team's runs around the run-rating expectation
    ex, ob = [], []
    for g in mod:
        key = grp.get((g['home'], g['season']))
        r = rr.get(key)
        if not r or g['away'] not in r['off']:
            continue
        hf = 1 if g['neutral'] else math.sqrt(r['hfa'])
        ex += [r['mu'] * g['pf'] * hf * r['off'][g['home']] * r['deff'][g['away']], r['mu'] * g['pf'] / hf * r['off'][g['away']] * r['deff'][g['home']]]
        ob += [g['hs'], g['as_']]
    ex, ob = np.array(ex), np.array(ob)
    excess = float(np.mean((ob - ex) ** 2 - ex))
    nb_r = float(np.mean(ex ** 2) / excess)
    run_hfa = float(np.mean([v['hfa'] for k, v in rr.items() if k[0] >= 1950]))
    print(f'home win share since 1950 {hw:.3f}; runs dispersion r = {nb_r:.2f}; home runs factor {run_hfa:.3f}')

    # ---------- team-seasons ----------
    ts = {}
    for g in games:
        for side in ('home', 'away'):
            t, s = g[side], g['season']
            key = (t, s)
            if key not in ts:
                ts[key] = dict(id=t, s=s, w=0, l=0, t=0, pw=0, pl=0, rs=0, ra=0, g=0,
                               eloStart=g['hpre' if side == 'home' else 'apre'], peak=-1, low=9999)
            r = ts[key]
            mine, theirs = (g['hs'], g['as_']) if side == 'home' else (g['as_'], g['hs'])
            post = g['hpost'] if side == 'home' else g['apost']
            if g['po']:
                if mine > theirs:
                    r['pw'] += 1
                elif mine < theirs:
                    r['pl'] += 1
            else:
                r['rs'] += mine
                r['ra'] += theirs
                r['g'] += 1
                r['w' if mine > theirs else 'l' if mine < theirs else 't'] += 1
            r['eloEnd'] = post
            r['peak'] = max(r['peak'], post)
            r['low'] = min(r['low'], post)

    # ---------- postseason series (Lahman SeriesPost) ----------
    fid_of = lambda y, tid: next((r['franchID'] for r in lteams if int(r['yearID']) == y and r['teamID'] == tid), None)
    tid_map = {(int(r['yearID']), r['teamID']): r['franchID'] for r in lteams}
    sp = []
    for r in series:
        y = int(r['yearID'])
        w, l = tid_map.get((y, r['teamIDwinner'])), tid_map.get((y, r['teamIDloser']))
        if not w or not l:
            print('series team not found', r)
            continue
        sp.append(dict(s=y, r=r['round'], w=w, l=l, ww=int(r['wins']), wl=int(r['losses']), wt=int(r['ties'] or 0)))
    last_series = {}
    for x in sp:
        for t, won in ((x['w'], True), (x['l'], False)):
            k = (t, x['s'])
            if k not in last_series or ROUND_ORDER[x['r']] > ROUND_ORDER[last_series[k][0]['r']]:
                last_series[k] = (x, won)
    champ = {(x['w'], x['s']) for x in sp if x['r'] in ('WS', 'NWS') and x['ww'] > x['wl']}  # 1890 was tied

    seasons = []
    for (t, s), r in sorted(ts.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        L = by_fid[(t, s)]
        lg = L['lgID']
        key = grp.get((t, s))
        p = rr.get(key) if key else None
        if p and t in p['off']:
            mu, o, d = p['mu'], p['off'][t], p['deff'][t]
        else:
            mu, o, d = (r['rs'] + r['ra']) / max(1, 2 * r['g']), 1.0, 1.0
        res = ''
        if (t, s) in last_series:
            x, won = last_series[(t, s)]
            nm = ROUNDS[x['r']]
            if x['r'] == 'WS' and s <= 1890:
                nm = "World's Series"
            res = ('Won ' if won else 'Lost ') + nm
            if x['ww'] == x['wl']:
                res = f'Tied {nm}'
            if not won and x['r'] in ('WS', 'NWS'):
                res = f"Won {SHORT.get(lg, lg)} pennant, lost {nm}"
        elif L['LgWin'] == 'Y':
            res = f'Won {SHORT.get(lg, lg)} pennant'
        elif L['DivWin'] == 'Y':
            res = f"Won {SHORT.get(lg, lg)} {dict(E='East', W='West', C='Central').get(L['divID'], '')}".rstrip()
        r.update(nm=L['name'], lg=lg, mu=round(mu, 3), pf=round(team_pf.get((t, s), 1.0), 3), off=round(o, 4), def_=round(d, 4),
                 res=res, champ=int((t, s) in champ), pen=int(L['LgWin'] == 'Y'), po_=int((t, s) in last_series),
                 lw=int(L['W']), ll=int(L['L']),
                 eloStart=round(r['eloStart'], 1), eloEnd=round(r['eloEnd'], 1), peak=round(r['peak'], 1), low=round(r['low'], 1))
        r['def'] = r.pop('def_')
        r['po'] = r.pop('po_')
        seasons.append(r)

    # ---------- teams ----------
    teams = {}
    for (t, s) in ts:
        e = teams.setdefault(t, dict(id=t, first=s, last=s))
        e['first'], e['last'] = min(e['first'], s), max(e['last'], s)
    for t, e in teams.items():
        e['nm'] = by_fid[(t, e['last'])]['name']
        e['active'] = int(t in ACTIVE)
        e['nel'] = int(pool(by_fid[(t, e['first'])]['lgID']) == 'nel')
        c = ACTIVE.get(t) or NEGRO_COLOURS.get(t) or ('#555b63', '#999999')
        e['c1'], e['c2'] = c[0], c[1]
        names = []
        for s in range(e['first'], e['last'] + 1):
            if (t, s) not in ts:
                continue
            n = by_fid[(t, s)]['name']
            if names and names[-1][2] == n:
                names[-1][1] = s
            else:
                names.append([s, s, n])
        e['names'] = names

    # ---------- per-franchise game files ----------
    tdir = os.path.join(out, 'teams')
    if os.path.isdir(tdir):
        shutil.rmtree(tdir)
    os.makedirs(tdir)
    per = defaultdict(list)
    for g in games:
        d = int(g['date'])
        for side, opp in (('home', 'away'), ('away', 'home')):
            hm = 2 if g['neutral'] else int(side == 'home')
            my, th = (g['hs'], g['as_']) if side == 'home' else (g['as_'], g['hs'])
            pre, post = (g['hpre'], g['hpost']) if side == 'home' else (g['apre'], g['apost'])
            pw = g['prob'] if side == 'home' else 1 - g['prob']
            per[g[side]].append([d, g[opp], hm, my, th, g['po'], round(pre, 1), round(post, 1), round(pw, 3)])
    for t, rows in per.items():
        json.dump(rows, open(os.path.join(tdir, t + '.json'), 'w', encoding='utf8'), separators=(',', ':'))

    # ---------- upsets: the 100 biggest per season, all postseason games, and per-season rates ----------
    up = defaultdict(list)
    rate = defaultdict(lambda: [0, 0.0, 0.0])
    for g in games:
        s = g['season']
        o = rate[s]
        o[0] += 1
        o[2] += max(g['prob'], 1 - g['prob'])
        if g['hs'] == g['as_']:
            o[1] += .5
            continue
        hw_ = g['hs'] > g['as_']
        pw = g['prob'] if hw_ else 1 - g['prob']
        if pw < .5:
            o[1] += 1
        w, l = (g['home'], g['away']) if hw_ else (g['away'], g['home'])
        we, le = (g['hpre'], g['apre']) if hw_ else (g['apre'], g['hpre'])
        up[s].append([int(g['date']), w, l, max(g['hs'], g['as_']), min(g['hs'], g['as_']),
                      2 if g['neutral'] else int(hw_), g['po'], round(we), round(le), round(pw, 4)])
    ulist = []
    for s, rows in up.items():
        rows.sort(key=lambda x: x[9])
        keep = rows[:100] + [x for x in rows[100:] if x[6]]
        ulist += keep
    ulist.sort(key=lambda x: x[0])

    # ---------- champions and pennants ----------
    champs = []
    for x in sorted(sp, key=lambda x: (x['s'], ROUND_ORDER[x['r']])):
        if x['r'] in ('WS', 'NWS', 'CS'):
            sc = f"{x['ww']}–{x['wl']}" + (f"–{x['wt']}" if x['wt'] else '')
            champs.append(dict(s=x['s'], k=x['r'], w=x['w'], l=x['l'], sc=sc, **({'tie': 1} if x['ww'] == x['wl'] else {})))
    have = {(c['s'], c['w']) for c in champs} | {(c['s'], c['l']) for c in champs}
    for r in lteams:
        y = int(r['yearID'])
        if r['LgWin'] == 'Y' and (r['franchID'], y) in ts and (y, r['franchID']) not in have:
            if pool(r['lgID']) == 'nel' and not (NEL_FIRST <= y <= NEL_LAST):
                continue
            champs.append(dict(s=y, k='PEN', lg=r['lgID'], w=r['franchID']))
    champs.sort(key=lambda c: (c['s'], c['k'] != 'WS', c['k']))

    lastd = max(g['date'] for g in games)
    meta = dict(K=K, HFA=HFA, regress=round(REGRESS, 4), mean=MEAN, newTeam=NEW_TEAM, nbR=round(nb_r, 2), homeWin=round(hw, 4), runHfa=round(run_hfa, 4),
                lastDate=f'{lastd[:4]}-{lastd[4:6]}-{lastd[6:]}', games=len(games), firstSeason=FIRST, lastSeason=LAST,
                nel=[NEL_FIRST, NEL_LAST], leagues=LEAGUES,
                rates={s: [o[0], round(o[1], 1), round(o[2], 1)] for s, o in sorted(rate.items())})
    w = lambda f, o: json.dump(o, open(os.path.join(out, f), 'w', encoding='utf8'), separators=(',', ':'), ensure_ascii=False)
    w('seasons.json', seasons)
    w('champions.json', champs)
    w('series.json', sorted(([x['s'], x['r'], x['w'], x['l'], x['ww'], x['wl'], x['wt']] for x in sp)))
    w('upsets.json', ulist)
    w('teams.json', sorted(teams.values(), key=lambda e: (not e['active'], e['nm'])))
    w('meta.json', meta)
    parks(raw, games, seasons, w)
    managers(raw, out, games, lteams, tid_map, ts, seasons, w)
    spray(raw, lteams, by_retro, w)
    rivalries(raw, w, {k: teams[k]['nm'] for k in ACTIVE if k in teams})
    print(f"{len(games)} games, {len(seasons)} team-seasons, {len(champs)} champions/pennants, {len(ulist)} upset rows, through {meta['lastDate']}")
    return games


ZONES = ('LF line', 'LF', 'LC', 'CF', 'RC', 'RF', 'RF line')
HR_RE = re.compile(r'^HR?(\d+)?(?=[/.+#!?]|$)')
LOC_RE = re.compile(r'^[FLGP]?([1-9]{1,2}[A-Z]*)[+-]?$')


def hr_zone(ev):
    """Field zone (0 LF line .. 6 RF line) of a Retrosheet home-run event, None if not recorded, False if not a HR."""
    ev = ev.split('.')[0]
    m = HR_RE.match(ev)
    if not m:
        return False
    loc = None
    for t in ev.split('/')[1:]:
        lm = LOC_RE.match(t)
        if lm:
            loc = lm.group(1)
            break
    if loc is None and m.group(1):
        loc = m.group(1)    # inside-the-park home run: the fielder who chased it
    if not loc:
        return None
    for pre, z in (('7L', 0), ('78', 2), ('7', 1), ('89', 4), ('8', 3), ('9L', 6), ('9', 5)):
        if loc.startswith(pre):
            return z
    return None


def spray(raw, lteams, by_retro, w):
    """hr.json from Retrosheet play-by-play (regular season): home runs by field zone for every team-season
    (hit and allowed, with its leading hitters) and every park-season. Skipped if raw/events is missing."""
    files = sorted(glob.glob(os.path.join(raw, 'events', '*eve.zip')))
    if not files:
        print('no raw/events: hr.json not rebuilt')
        return
    people, lid = {}, {}
    for r in csv.DictReader(open(os.path.join(raw, 'lahman', 'People.csv'), encoding='utf-8-sig')):
        if r['retroID']:
            people[r['retroID']] = (r['nameFirst'] + ' ' + r['nameLast']).strip()
            lid[r['retroID']] = (r['playerID'], r['bats'])
    # official career home runs and seasons: every league in Lahman's Batting except the NA (1871-75), as elsewhere here
    off_hr, off_yr = Counter(), defaultdict(set)
    for r in csv.DictReader(open(os.path.join(raw, 'lahman', 'Batting.csv'), encoding='utf-8-sig')):
        if r['lgID'] != 'NA':
            off_hr[r['playerID']] += int(r['HR'] or 0)
            off_yr[r['playerID']].add(int(r['yearID']))
    zero = lambda: [0] * 8           # 7 zones + home runs with no zone
    hit, alw, park = defaultdict(zero), defaultdict(zero), defaultdict(zero)
    bat = defaultdict(zero)          # (fid, season, batter) -> zones
    skipped = Counter()
    for f in files:
        zf = zipfile.ZipFile(f)
        for nm in zf.namelist():
            if not nm.upper().endswith(('.EVA', '.EVN')):
                continue
            s = int(re.match(r'\d{4}', nm).group())
            info = {}
            for line in zf.read(nm).decode('latin1').splitlines():
                if line.startswith('id,'):
                    info = {}
                elif line.startswith('info,'):
                    _, k, *v = line.split(',')
                    info[k] = ','.join(v)
                elif line.startswith('play,'):
                    x = line.split(',')
                    z = hr_zone(x[6])
                    if z is False:
                        continue
                    v, h = by_retro.get((s, info.get('visteam'))), by_retro.get((s, info.get('hometeam')))
                    if not v or not h:
                        skipped['team'] += 1
                        continue
                    b, fl = (v, h) if x[2] == '0' else (h, v)
                    zi = 7 if z is None else z
                    hit[(b['franchID'], s)][zi] += 1
                    alw[(fl['franchID'], s)][zi] += 1
                    park[(info.get('site'), s)][zi] += 1
                    bat[(b['franchID'], s, x[3])][zi] += 1
    lah = {(r['franchID'], int(r['yearID'])): r for r in lteams}
    by_ts = defaultdict(list)
    for (fid, s, pid), zs in bat.items():
        by_ts[(fid, s)].append((pid, zs))
    t = {}
    for k in sorted(hit.keys() | alw.keys()):
        L = lah.get(k)
        tops = sorted(by_ts[k], key=lambda q: (-sum(q[1][:7]), -sum(q[1])))[:12]
        t[f'{k[0]}|{k[1]}'] = [hit[k], alw[k], int(L['HR']) if L else None, int(L['HRA']) if L else None,
                               [[people.get(pid, pid), zs, pid] for pid, zs in tops if sum(zs[:7])]]
    pk = defaultdict(list)
    for (pid, s), zs in sorted(park.items(), key=lambda q: q[0][1]):
        pk[pid].append([s] + zs)
    w('hr.json', dict(zones=ZONES, t=t, p=pk))
    # career charts: every hitter with 10+ home runs in the play-by-play
    car = defaultdict(list)
    for (fid, s, pid), zs in bat.items():
        car[pid].append([s, fid] + zs)
    hitters = {}
    for pid, rows in car.items():
        if sum(sum(r[2:]) for r in rows) < 10:
            continue
        L, bats = lid.get(pid, (None, ''))
        yrs = off_yr.get(L) or {r[0] for r in rows}
        hitters[pid] = [people.get(pid, pid), off_hr.get(L), min(yrs), max(yrs), bats, sorted(rows)]
    w('hitters.json', hitters)
    print(f'hitters.json: {len(hitters)} hitters')
    tot = sum(sum(v) for v in hit.values())
    print(f'hr.json: {tot} home runs in play-by-play, {sum(sum(v[:7]) for v in hit.values())} with a zone, '
          f'{len(t)} team-seasons, {len(pk)} parks; skipped {dict(skipped)}')


def rivalries(raw, w, names):
    """rivalries.json from KnowRivalry's fan survey (CC BY-SA, saved team pages in raw/knowrivalry/):
    every MLB dyad with each side's rivalry points (fans of a team share 100 points among its rivals)."""
    pages = sorted(glob.glob(os.path.join(raw, 'knowrivalry', '*-[0-9]*.html')))
    if not pages:
        print('no raw/knowrivalry: rivalries.json not rebuilt')
        return
    norm = lambda x: re.sub(r'[^a-z]', '', x.lower().replace('of anaheim', ''))
    def to_fid(slug):
        nm = norm(re.sub(r'-\d+$', '', slug))
        for k, v in names.items():
            if norm(v) == nm:
                return k
        raise KeyError(slug)
    dy = {}
    for f in pages:
        h = open(f, encoding='utf8').read()
        for b in h.split('class="rivalry-meter rivalry-meter-aggregate')[1:]:
            m = re.search(r'/team/([a-z0-9-]+)/rival/([a-z0-9-]+)/', b)
            nums = re.findall(r'>\s*(\d{1,3}\.\d)\s*<', re.sub(r'<svg.*?</svg>', '', b[:6000], flags=re.S))
            if not m or len(nums) < 3:
                continue
            a, c = to_fid(m.group(1)), to_fid(m.group(2))
            pa, agg, pc = float(nums[0]), float(nums[1]), float(nums[2])
            key = tuple(sorted((a, c)))
            dy[key] = dict(a=a, b=c, pa=pa, pb=pc, agg=agg) if key[0] == a else dict(a=c, b=a, pa=pc, pb=pa, agg=agg)
    out = sorted(dy.values(), key=lambda d: -d['agg'])
    w('rivalries.json', out)
    print(f'rivalries.json: {len(out)} rivalries from KnowRivalry; top {out[0]}')


def parks(raw, games, seasons, w):
    """parks.json (every park with regular-season home games: home record, home edge over Elo, run factor),
    home/road records on each team-season, and home-field advantage by season in meta-like hfa.json.
    Neutral-site games are left out. Home edge = home win share minus the share Elo expected with no home field.
    Run factor = runs per game at the park / runs per game in the same team-seasons' road games."""
    info = {r['PARKID']: r for r in csv.DictReader(open(os.path.join(raw, 'ballparks', 'ballparks.csv'), encoding='latin1'))}
    srow = {(r['id'], r['s']): r for r in seasons}
    road = defaultdict(lambda: [0, 0])                      # (team, season) -> [games, runs] on the road
    hp = defaultdict(lambda: dict(g=0, w=0, l=0, e=0.0, r=0))  # (park, team, season)
    hfa = defaultdict(lambda: dict(g=0, hw=0.0, e=0.0, hr=0, ar=0))  # (pool, season)
    for g in games:
        if g['po'] or g['neutral']:
            continue
        s, t = g['season'], g['home']
        for side, team in (('home', t), ('away', g['away'])):
            r = srow[(team, s)]
            won = (g['hs'] > g['as_']) if side == 'home' else (g['as_'] > g['hs'])
            lost = (g['hs'] < g['as_']) if side == 'home' else (g['as_'] < g['hs'])
            k = ('hw', 'hl') if side == 'home' else ('aw', 'al')
            r[k[0]] = r.get(k[0], 0) + int(won)
            r[k[1]] = r.get(k[1], 0) + int(lost)
        rd_ = road[(g['away'], s)]
        rd_[0] += 1
        rd_[1] += g['hs'] + g['as_']
        p0 = 1 / (1 + 10 ** (-(g['hpre'] - g['apre']) / 400))   # Elo chance with no home field
        x = hp[(g['park'], t, s)]
        x['g'] += 1
        x['w'] += int(g['hs'] > g['as_'])
        x['l'] += int(g['hs'] < g['as_'])
        x['e'] += p0
        x['r'] += g['hs'] + g['as_']
        h = hfa[(pool(g['hlg']), s)]
        h['g'] += 1
        h['hw'] += 1 if g['hs'] > g['as_'] else .5 if g['hs'] == g['as_'] else 0
        h['e'] += p0
        h['hr'] += g['hs']
        h['ar'] += g['as_']
    pk = defaultdict(lambda: dict(g=0, w=0, l=0, e=0.0, r=0, exp_r=0.0, ys=[], teams=Counter(), yrs=defaultdict(set)))
    main_park = {}
    for (park, t, s), x in sorted(hp.items(), key=lambda kv: (kv[0][2], kv[0][0])):
        rg = road[(t, s)]
        rr_ = rg[1] / rg[0] if rg[0] else None
        P = pk[park]
        P['g'] += x['g']
        P['w'] += x['w']
        P['l'] += x['l']
        P['e'] += x['e']
        if rr_:
            P['r'] += x['r']
            P['exp_r'] += x['g'] * rr_
        P['teams'][t] += x['g']
        P['yrs'][t].add(s)
        P['ys'].append([s, t, x['g'], x['w'], x['l'], round(x['r'] / x['g'], 2), round(x['r'] / x['g'] / rr_, 3) if rr_ else None])
        if x['g'] > main_park.get((t, s), (None, 0))[1]:
            main_park[(t, s)] = (park, x['g'])
    for (t, s), (park, _) in main_park.items():
        srow[(t, s)]['pk'] = park
    plist = []
    for park, P in pk.items():
        i = info[park]
        nm = [n.strip() for n in i['NAME'].split(';') if n.strip()]
        aka = [n.strip() for n in i['AKA'].split(';') if n.strip()]
        nel = all(pool(srow[(y[1], y[0])]['lg']) == 'nel' for y in P['ys'])
        nm = nm or aka[:1] or [f"{i['CITY'].strip()} park ({park})"]
        plist.append(dict(id=park, nm=nm[0], aka=[n for n in nm[1:] + aka if n != nm[0]], city=i['CITY'].strip(), st=i['STATE'].strip(), nel=int(nel),
                          s0=min(y[0] for y in P['ys']), s1=max(y[0] for y in P['ys']), g=P['g'], w=P['w'], l=P['l'],
                          edge=round((P['w'] + (P['g'] - P['w'] - P['l']) / 2 - P['e']) / P['g'], 4),
                          pf=round(P['r'] / P['exp_r'], 3) if P['exp_r'] else None,
                          teams=[[t, min(P['yrs'][t]), max(P['yrs'][t]), n] for t, n in P['teams'].most_common()], ys=P['ys']))
    cpath = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'park_coords.json')
    coords = json.load(open(cpath, encoding='utf8')) if os.path.exists(cpath) else {}
    for p in plist:   # [lat, lon, 1 if from the park's own Wikipedia article else 0 (city)] from scripts/geo.py
        c = coords.get(p['id'])
        if c:
            p['ll'] = [c[0], c[1], c[3]]
    plist.sort(key=lambda p: -p['g'])
    w('parks.json', plist)
    w('hfa.json', {p_: {s: [h['g'], round(h['hw'], 1), round(h['e'], 1), h['hr'], h['ar']] for (pp, s), h in sorted(hfa.items()) if pp == p_}
                   for p_ in ('mlb', 'nel')})
    print(f'{len(plist)} parks')


def managers(raw, out, games, lteams, tid_map, ts, seasons, w):
    """managers.json from Lahman Managers.csv (official records, Negro Leagues included) and the game
    logs' manager of every MLB game (Elo gained and postseason record). Pennants and titles go to the
    manager of the team's last game (Negro Leagues: its last manager in Lahman)."""
    rd = lambda f: list(csv.DictReader(open(os.path.join(raw, 'lahman', f), encoding='utf-8-sig')))
    people = {r['playerID']: r for r in rd('People.csv')}
    by_retro = {r['retroID']: r['playerID'] for r in people.values() if r['retroID']}
    rows = [r for r in rd('Managers.csv') if r['lgID'] != 'NA']
    # per manager, franchise and season, from the games
    per = defaultdict(lambda: dict(g=0, d=0.0, pw=0, pl=0, first=None, last=None))
    last_mgr = {}   # who managed the team's last game
    for g in games:
        if 'hm' not in g:
            continue
        for side, mid in (('home', g['hm']), ('away', g['am'])):
            pid = by_retro.get(mid)
            if not pid:
                continue
            pre, post = (g['hpre'], g['hpost']) if side == 'home' else (g['apre'], g['apost'])
            last_mgr[(g[side], g['season'])] = pid
            x = per[(pid, g[side], g['season'])]
            x['g'] += 1
            x['d'] += post - pre
            if x['first'] is None:
                x['first'] = pre
            x['last'] = post
            if g['po']:
                mine, theirs = (g['hs'], g['as_']) if side == 'home' else (g['as_'], g['hs'])
                if mine > theirs:
                    x['pw'] += 1
                elif mine < theirs:
                    x['pl'] += 1
    srow = {(r['id'], r['s']): r for r in seasons}
    by_ts = defaultdict(list)
    for r in rows:
        fid = tid_map.get((int(r['yearID']), r['teamID']))
        if fid and (fid, int(r['yearID'])) in ts:
            by_ts[(fid, int(r['yearID']))].append(r)
    mgrs = {}
    for (fid, s), rs in by_ts.items():
        rs.sort(key=lambda r: int(r['inseason']))
        sr = srow[(fid, s)]
        sr['mg'] = [[r['playerID'], int(r['W']), int(r['L'])] for r in rs]
        lm = last_mgr.get((fid, s))
        fin = max((i for i, r in enumerate(rs) if r['playerID'] == lm), default=len(rs) - 1)
        for i, r in enumerate(rs):
            pid = r['playerID']
            pp = people[pid]
            m = mgrs.setdefault(pid, dict(id=pid, nm=f"{pp['nameFirst']} {pp['nameLast']}".strip(), st=[]))
            final = i == fin
            x = per.get((pid, fid, s))
            if x and x['g']:
                e0, e1, d, eg, pw, pl = x['first'], x['last'], x['d'], x['g'], x['pw'], x['pl']
            elif len(rs) == 1:   # Negro Leagues: no game-by-game manager, but one manager all season
                e0, e1, d, eg, pw, pl = sr['eloStart'], sr['eloEnd'], sr['eloEnd'] - sr['eloStart'], sr['g'] + sr['pw'] + sr['pl'], sr['pw'], sr['pl']
            else:
                e0 = e1 = None
                d, eg, pw, pl = 0.0, 0, 0, 0
            m['st'].append([fid, s, int(r['W']), int(r['L']), int(r['G']), int(r['inseason']), int(final),
                            None if e0 is None else round(e0, 1), None if e1 is None else round(e1, 1), round(d, 1), eg, pw, pl,
                            int(final and sr['pen']), int(final and sr['champ'])])
    out_l = []
    for m in mgrs.values():
        st = sorted(m['st'], key=lambda x: (x[1], x[5]))
        out_l.append(dict(id=m['id'], nm=m['nm'], st=st))
    out_l.sort(key=lambda m: -sum(x[2] for x in m['st']))
    w('managers.json', out_l)
    w('seasons.json', seasons)
    print(f'{len(out_l)} managers')

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
