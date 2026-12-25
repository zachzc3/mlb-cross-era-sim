"""A modeled map of MLB fan bases, county by county (an estimate, not a survey). Built like the Cross-Era College
Football Simulator's fan map, with baseball's signals, and like the NBA site's, also run season by season.
Usage: python -I build_fanmap.py <site_dir> <raw_dir> <wiki_views.json> <county_births.json>
Reads from raw_dir: census/counties-10m.json (us-atlas 3, ISC; Census cartographic boundaries), census/co-est2024-alldata.csv
(Census Bureau county population estimates, July 2024, public domain) and gl1871_<last season>/gl*.txt (Retrosheet game logs, for
home crowds). From site_dir: seasons.json, parks.json, teams.json.

TODAY (fanmap.json). Each of the 30 clubs gets a popularity index, a weighted geometric mean of three signals against the
average club: English Wikipedia pageviews of its article (the median year of 2016-2025, the Athletics' of 2016-19 before
the relocation news; counted double; wiki_views.json from fetch_wiki_views.py, CC0), its median season home crowd
(2015-2026 without 2020, counted double) and its October points (postseason appearances, pennants and titles, every
season, plus 10; seasons in another city count a third; counted half). Its share of fans is the index to the power G.
How national: Wikipedia interest beyond what its home crowds predict (least-squares residual of log views on log crowd),
0.30 + 0.35 x that, between LAM0 and LAM1, at most LAMH + (LAM1 - LAMH) x October points / the most.

SEASON BY SEASON (fanhist.json), after every season from FIRST on, for the clubs of the major leagues that season (AL, NL
and the 1914-15 Federal League; the Negro Leagues' fan bases can't be told apart by place, so they're left out), each
at that season's home park. No pageviews. The index is a weighted geometric mean of
  market   people around the park (populations x 1 / (1 + (miles / 40)^3)), weight WM;
  legacy   the franchise's record, every season counting half as much after HL seasons and 30% in another city:
           3 for a title, 1 for a pennant, 0.4 for a postseason trip, plus its season-end Elo edge per 100 points; WL;
  winning  this season and the two before (weights 3, 2, 1): Elo edge per 100 points, 1.5 for a title, 0.5 a pennant; WR;
  crowds   its home crowd against that season's average club, the same three seasons (where the logs have it); WC;
with shares = index to the power GH, one power for every season, set so the last season's biggest quarter of the clubs
hold what they hold today (TOPQ); today's popularity counts WT0 for the last season, halving every HLT back. How national: GLOB's base (radio,
then television, cable and the internet) plus LR x winning z and 0.05 x legacy z, up to a ceiling that rises with it.

SPREAD (both). A club's fans split between a national following and a local base. The local base spreads by population times
    1 / (1 + (miles / D')^K)   (distance counted as at least FLOOR miles; D' = D x (fan share / average share)^SB, never
    under D: a big club's local base reaches further; for the Braves and Cubs from 1977, cable superstations, SW of it reaches SUPER x further,
    and RADIO for the Cardinals of 1926-57, on KMOX)
plus a home core (HC of the local base, within about DH miles of the park), times OUT outside the club's state (none
within NEAR[0] miles of the park, fading to the full OUT by NEAR[1]: New Jersey for the Yankees, Kentucky for the Reds)
and OUTC across the Canadian border either way. The national following spreads by population times
1 / (1 + (miles / d2)^K2), d2 from D2 to D2 x R2 the more national the club. Canada is modeled as 17 regions (2021 Census
populations, Statistics Canada, rounded) so Canadian clubs' fans aren't all placed in the US; they aren't drawn.
TRANSPLANTS: KEEP of a county's residents born in another state keep that state's fan mix; people born abroad take up
the local mix; ADOPT of the transplants who drop their old team take up the local mix's in-state clubs; INM x min(1,
people / PM) of residents born in the state bring the rest of the state's mix (county_births.json, 2024 ACS microdata;
built by build_county_births.py for the college football site). Every club then keeps its size. Every season uses
today's populations and birthplaces, so the history shows how winning and moves shift fans, not how the country moved.

Writes fanmap.json {"teams": [[id, name, color, popularity x100, share of US fans %, counties led, people in counties
led, national %, Wikipedia views a year, median crowd, October points, park lat, park lon], ...], "c": {fips: [population,
[[team index, share %], ...]]}, "meta"}, fanhist.json {"f": [fips...], "y": {season: {"t": [[id, share %, counties led,
people in them, national %, park lat, park lon], ...], "l": two characters per county in the order of f: the leader's
index (chr(48 + i)) and its lead over second in 5-point steps (a digit)}}} and counties.json (counties and states only).
"""
import csv, json, math, os, statistics, sys
from collections import Counter, defaultdict
import numpy as np

site, raw, wiki_p, births_p = sys.argv[1:5]
D, K, OUT, OUTC, FLOOR = 100.0, 3.5, 0.6, 0.1, 25.0
HC, DH = 0.15, 8.0
D2, R2, K2 = 400.0, 6.0, 1.5
LAM0, LAM1, LAMH = 0.10, 0.40, 0.15
SB, G = 0.25, 1.5
NEAR = (40.0, 100.0)
KEEP, ADOPT, INM, PM = 0.6, 0.5, 0.3, 1e6
# Settings were checked (not fitted) against the leaders of 74 counties where the New York Times' 2014 Facebook map, Matt
# Sorenson's follower map and Vivid Seats' county map agree; those maps are not inputs. 69 match; the misses are the
# smaller club of a shared market (Queens for the Mets, Orange County for the Angels), Davenport, New Orleans and
# Fresno. Before TV territories and Triple-A clubs were added 67 matched (Des Moines, Boise and Anchorage were missed).
SUPER, SUPER0, SW = 2.0, 1977, 0.5   # the Braves (TBS) and Cubs (WGN) on national cable superstations from 1977: a wider region
RADIO = (1.6, 1926, 1957)   # the Cardinals on KMOX's clear-channel signal and their radio network, the westernmost and
                            # southernmost club until the Dodgers and Giants moved west: a wider region in those seasons
# Home television territories (the regional-network areas where a club's games are blacked out on MLB.TV), by state with a
# few states split by area; from Wikipedia's "Major League Baseball blackout policy" and the Commons map "MLB Blackout
# Areas.svg" (CC BY-SA), coded by hand. Iowa is blacked out for six clubs but not all are carried
# there (the article's example: the Brewers' network isn't), so here the Cubs count statewide, the Twins in the north, the
# Royals in the southwest, the Cardinals in the southeast, and the Brewers and White Sox nowhere. Inside its territory a club's local reach is TVD times longer, ignores state lines
# and never falls below TVF of its home strength (Alaska and Hawaii). Used today and for seasons from TV0 (regional
# cable), with today's territories.
TVD, TVF, TV0 = 2.5, 0.04, 1985
TVT = {'SEA': 'WA OR ID MT AK', 'COL': 'CO WY UT NM MT NE:w KS:w SD:w', 'ARI': 'AZ NM UT NV:s',
       'LAD': 'CA:s NV:s HI', 'ANA': 'CA:s NV:s HI', 'SDP': 'CA:sd NV:s HI', 'SFG': 'CA:n NV HI', 'OAK': 'CA:n NV HI',
       'TEX': 'TX OK AR LA NM:e', 'HOU': 'TX OK AR LA NM:e', 'KCR': 'MO:w KS NE OK AR IA:sw',
       'STL': 'MO IL:s AR IA:se KY:w TN:w IN:sw OK MS:n', 'CHC': 'IL:n IN:n IA', 'CHW': 'IL:n IN:n',
       'MIL': 'WI MI:up', 'MIN': 'MN IA:n ND SD WI:w', 'DET': 'MI OH:nw', 'CLE': 'OH PA:nw',
       'CIN': 'OH:sw KY IN:se WV TN:e', 'PIT': 'PA:w WV OH:e MD:w NY:sw', 'ATL': 'GA AL SC NC TN MS FL:n',
       'FLA': 'FL', 'TBD': 'FL', 'WSN': 'MD DC VA DE PA:sc WV:e NC', 'BAL': 'MD DC VA DE PA:sc WV:e NC',
       'PHI': 'PA:e NJ:s DE', 'NYY': 'NY NJ:n CT:sw PA:ne', 'NYM': 'NY NJ:n CT:sw PA:ne', 'BOS': 'MA RI NH VT ME CT'}
TVA = {'w': lambda la, lo: lo < -100, 's': lambda la, lo: la < 37.0, 'sd': lambda la, lo: la < 33.5,
       'n': lambda la, lo: la >= 35.8, 'e': lambda la, lo: lo > -104,
       'up': lambda la, lo: (la > 45.5) & (lo < -84)}
TVS = {('MO', 'w'): lambda la, lo: lo < -91.5, ('IL', 's'): lambda la, lo: la < 40.0, ('IL', 'n'): lambda la, lo: la >= 40.0,
       ('KY', 'w'): lambda la, lo: lo < -86.0, ('TN', 'w'): lambda la, lo: lo < -87.5, ('TN', 'e'): lambda la, lo: lo > -85.5,
       ('IN', 'sw'): lambda la, lo: (lo < -86.5) & (la < 39.5), ('IN', 'n'): lambda la, lo: la > 40.5,
       ('IN', 'se'): lambda la, lo: (lo > -86.0) & (la < 39.8), ('MS', 'n'): lambda la, lo: la > 33.5,
       ('OH', 'nw'): lambda la, lo: (la > 40.8) & (lo < -83.0), ('OH', 'sw'): lambda la, lo: (la < 40.0) & (lo < -83.0),
       ('OH', 'e'): lambda la, lo: lo > -81.5, ('PA', 'nw'): lambda la, lo: (la > 41.3) & (lo < -79.0),
       ('PA', 'w'): lambda la, lo: lo < -79.0, ('PA', 'e'): lambda la, lo: lo > -76.5,
       ('PA', 'sc'): lambda la, lo: (lo > -78.5) & (lo < -76.0) & (la < 40.5), ('PA', 'ne'): lambda la, lo: (la > 41.0) & (lo > -76.5),
       ('MD', 'w'): lambda la, lo: lo < -78.0, ('NY', 'sw'): lambda la, lo: (lo < -78.5) & (la < 42.6),
       ('WV', 'e'): lambda la, lo: lo > -78.5, ('NJ', 'n'): lambda la, lo: la > 40.3, ('NJ', 's'): lambda la, lo: la <= 40.3,
       ('CT', 'sw'): lambda la, lo: lo < -72.8, ('FL', 'n'): lambda la, lo: (la > 29.8) & (lo < -82.0),
       ('WI', 'w'): lambda la, lo: lo < -90.5, ('IA', 'n'): lambda la, lo: la > 42.9,
       ('IA', 'sw'): lambda la, lo: (lo < -94.0) & (la < 41.8), ('IA', 'se'): lambda la, lo: (lo > -92.3) & (la < 41.6)}
# Triple-A affiliates (Wikipedia's International League and Pacific Coast League articles): a club's local pull gets AAW of
# its home strength around its top farm club's park, fading by AAR miles. Today and seasons from AA0 (the 2021 alignment).
AAW, AAR, AA0 = 0.3, 70.0, 2021
AAA = {'TOR': (42.883, -78.867), 'CHW': (35.228, -80.849), 'TBD': (35.992, -78.904), 'FLA': (30.325, -81.643),
       'PHI': (40.626, -75.453), 'BAL': (36.843, -76.279), 'WSN': (43.158, -77.620), 'NYY': (41.360, -75.684),
       'NYM': (43.079, -76.165), 'BOS': (42.257, -71.800), 'CLE': (39.969, -83.011), 'ATL': (34.041, -83.992),
       'PIT': (39.765, -86.168), 'CHC': (41.580, -93.616), 'CIN': (38.256, -85.745), 'STL': (35.143, -90.049),
       'MIL': (36.173, -86.785), 'KCR': (41.151, -96.107), 'MIN': (44.950, -93.085), 'DET': (41.648, -83.539),
       'COL': (35.070, -106.629), 'SDP': (31.790, -106.423), 'LAD': (35.465, -97.508), 'TEX': (30.527, -97.631),
       'HOU': (29.623, -95.647), 'OAK': (36.152, -115.329), 'ARI': (39.528, -119.809), 'SFG': (38.580, -121.514),
       'ANA': (40.741, -111.893), 'SEA': (47.238, -122.498)}
FIRST = 1901
DRAWW = 0.5                   # TV draw's weight in today's popularity (log fans per log viewers, before G)
WT0, HLT = 10.0, 40.0        # weight of today's popularity in the history, halving every HLT seasons back
HL = 25.0                   # legacy halves every HL seasons: baseball fandom is passed down
WM, WL, WR, WC = 1.5, 1.5, 0.6, 1.0
GLOB = (1920, 2010, 0.04, 0.20)   # base national share: GLOB[2] by GLOB[0] (before radio) to GLOB[3] by GLOB[1]
LR = 0.06
for _k in ('SUPER', 'SW', 'D', 'K', 'OUT', 'OUTC', 'FLOOR', 'HC', 'DH', 'D2', 'R2', 'K2', 'LAM0', 'LAM1', 'LAMH', 'SB', 'G', 'KEEP',
           'ADOPT', 'INM', 'PM', 'HL', 'WM', 'WL', 'WR', 'WC', 'LR', 'FIRST', 'DRAWW', 'WT0', 'HLT', 'TVD', 'TVF', 'AAW', 'AAR'):
    if os.environ.get('FM_' + _k): globals()[_k] = float(os.environ['FM_' + _k])   # FM_<name>=value, for tuning
FIRST = int(FIRST)
CANST = ('ON', 'ONT', 'QUE', 'QC')

def miles(a1, o1, a2, o2):
    p1, p2 = np.radians(a1), np.radians(a2); dp = p2 - p1; dl = np.radians(np.asarray(o2) - np.asarray(o1))
    h = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 3958.8 * 2 * np.arcsin(np.sqrt(h))

TM = {t['id']: t for t in json.load(open(os.path.join(site, 'teams.json'), encoding='utf8'))}
S = json.load(open(os.path.join(site, 'seasons.json'), encoding='utf8'))
SX = {(r['id'], r['s']): r for r in S}
PK = {p['id']: p for p in json.load(open(os.path.join(site, 'parks.json'), encoding='utf8'))}
WV = json.load(open(wiki_p, encoding='utf8'))
LAST = max(r['s'] for r in S)

# ---- counties (US) and Canadian regions
T = json.load(open(os.path.join(raw, 'census', 'counties-10m.json'), encoding='utf8'))
sc, tr = T['transform']['scale'], T['transform']['translate']
arcs = []
for a in T['arcs']:
    x = y = 0; pts = []
    for dx, dy in a: x += dx; y += dy; pts.append((x * sc[0] + tr[0], y * sc[1] + tr[1]))
    arcs.append(pts)
def ring_pts(ring):
    out = []
    for i in ring: out += arcs[i] if i >= 0 else arcs[~i][::-1]
    return out
ABBR2 = ['AL','AK','AZ','AR','CA','CO','CT','DE','DC','FL','GA','HI','ID','IL','IN','IA','KS','KY','LA','ME','MD','MA','MI','MN','MS','MO','MT','NE','NV','NH','NJ','NM','NY','NC','ND','OH','OK','OR','PA','RI','SC','SD','TN','TX','UT','VT','VA','WA','WV','WI','WY']
FIPS = [1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34,
        35, 36, 37, 38, 39, 40, 41, 42, 44, 45, 46, 47, 48, 49, 50, 51, 53, 54, 55, 56]
STF = {'%02d' % f: a for f, a in zip(FIPS, ABBR2)}
pops = {}
with open(os.path.join(raw, 'census', 'co-est2024-alldata.csv'), encoding='latin-1') as f:
    for row in csv.DictReader(f):
        if row['SUMLEV'] == '050': pops[row['STATE'] + row['COUNTY']] = int(row['POPESTIMATE2024'])
counties = []
for g in T['objects']['counties']['geometries']:
    rings = g['arcs'] if g['type'] == 'Polygon' else [r for p in g['arcs'] for r in p]
    pts = ring_pts(rings[0]) if g['type'] == 'Polygon' else [q for r in rings for q in ring_pts(r)]
    counties.append({'f': g['id'], 'lat': sum(p[1] for p in pts) / len(pts), 'lon': sum(p[0] for p in pts) / len(pts),
                     'st': STF.get(g['id'][:2], ''), 'pop': pops.get(g['id'])})
# Connecticut's 2024 estimates use planning regions, not the old counties: spread the state total by the 2020 split
CT20 = {'09001': 957419, '09003': 899498, '09005': 185186, '09007': 164245, '09009': 864835, '09011': 268555, '09013': 149788, '09015': 116418}
ct_tot = sum(v for k, v in pops.items() if k.startswith('09'))
for c in counties:
    if c['pop'] is None and c['f'] in CT20: c['pop'] = round(ct_tot * CT20[c['f']] / sum(CT20.values()))
    if c['f'] == '02261' and c['pop'] is None: c['pop'] = pops.get('02063', 0) + pops.get('02066', 0)   # Valdez-Cordova split in 2019
miss = [c['f'] for c in counties if c['pop'] is None and c['st']]
if miss: print('no population for', len(miss), 'counties, e.g.', miss[:5])
US = [c for c in counties if c['st'] and c['pop']]
CANADA = [('Toronto', 6202000, 43.70, -79.40), ('Hamilton-Niagara', 1250000, 43.15, -79.6), ('Kitchener-London-Windsor', 1500000, 42.95, -81.3),
          ('Ottawa', 1070000, 45.35, -75.75), ('Eastern Ontario', 900000, 44.4, -77.0), ('Central Ontario', 2300000, 44.6, -79.6),
          ('Northern Ontario', 800000, 47.5, -81.5), ('Montreal', 4292000, 45.50, -73.60), ('Gatineau', 420000, 45.48, -75.70),
          ('Rest of Quebec', 3790000, 46.8, -71.6), ('Vancouver', 2643000, 49.25, -123.0), ('Rest of British Columbia', 2357000, 49.9, -119.5),
          ('Calgary', 1481000, 51.05, -114.07), ('Edmonton', 1418000, 53.55, -113.5), ('Rest of Alberta', 1363000, 52.3, -113.8),
          ('Prairies', 2470000, 50.4, -102.0), ('Atlantic Canada', 2410000, 45.6, -63.8)]
ALL = US + [{'f': 'CA-' + n, 'lat': la, 'lon': lo, 'st': 'CAN', 'pop': p} for n, p, la, lo in CANADA]
NU, NC = len(US), len(ALL)
POP = np.array([c['pop'] for c in ALL], float)
LAT = np.array([c['lat'] for c in ALL]); LON = np.array([c['lon'] for c in ALL])
CST = np.array([c['st'] for c in ALL]); ISCAN = CST == 'CAN'
SI = {a: i for i, a in enumerate(ABBR2)}
S0 = np.array([SI.get(c['st'], -1) for c in ALL])
BIRTHS = json.load(open(births_p))
B = np.zeros((NC, 51)); OWNB = np.zeros(NC)            # residents born in another state (by state), and in their own
for j, c in enumerate(US):
    for b, x in BIRTHS.get(c['f'], []):
        if b < 51 and b != S0[j]: B[j, b] = x
        elif b == S0[j]: OWNB[j] = x
TB = B.sum(1)
STATE_ROWS = [np.where(S0 == s)[0] for s in range(51)]
STPOP = np.array([POP[r].sum() for r in STATE_ROWS])

def tv_mask(tid):
    m = np.zeros(NC, bool)
    for tok in TVT.get(tid, '').split():
        st, _, part = tok.partition(':')
        g = CST == st
        if part: g &= np.asarray((TVS.get((st, part)) or TVA[part])(LAT, LON), bool)
        m |= g
    return m
TVM = {k: tv_mask(k) for k in TVT}

def model(teams, size, lam, super_on, y=None):
    """fans per resident, every county and Canadian region x club"""
    n = len(teams); F = np.zeros((NC, n)); avg = 1 / n
    for i, t in enumerate(teams):
        d0 = miles(LAT, LON, t['lat'], t['lon']); d = np.maximum(FLOOR, d0)
        tcan = t['st'] in CANST; cross = ISCAN != tcan
        near = np.clip((NEAR[1] - d0) / (NEAR[1] - NEAR[0]), 0, 1)
        f = np.where(cross, OUTC, np.where((CST == t['st']) | tcan, 1.0, OUT + (1 - OUT) * near))
        dl = D * max(1.0, (size[i] / avg) ** SB)
        if y and t['id'] == 'STL' and RADIO[1] <= y <= RADIO[2]: dl *= RADIO[0]
        tv = (y is None or y >= TV0) and t['id'] in TVM
        if tv: m = TVM[t['id']]; f = np.where(m, 1.0, f)
        def base(dl):
            r = f / (1 + (d / (np.where(m, dl * TVD, dl) if tv else dl)) ** K)
            if tv: r = np.where(m, np.maximum(r, TVF), r)
            if (y is None or y >= AA0) and t['id'] in AAA:
                r = r + AAW / (1 + (np.maximum(FLOOR, miles(LAT, LON, *AAA[t['id']])) / AAR) ** 3)
            return r / (r * POP).sum()
        row = base(dl)
        if super_on and t['id'] in ('ATL', 'CHC'):    # the superstation is a wider layer on top of the usual local base
            row = (1 - SW) * row + SW * base(dl * SUPER)
        rowh = f / (1 + (np.maximum(5.0, d0) / DH) ** 3)
        d2 = D2 * R2 ** min(1.0, max(0.0, (lam[i] - LAM0) / (LAM1 - LAM0)))
        row2 = np.where(cross, OUTC, 1.0) / (1 + (d / d2) ** K2)
        loc = (1 - HC) * row + HC * rowh / (rowh * POP).sum()
        F[:, i] = size[i] * (lam[i] * row2 / (row2 * POP).sum() + (1 - lam[i]) * loc)
    # transplants (US counties)
    sttot = np.array([(F[r] * POP[r, None]).sum(0) if len(r) else np.zeros(n) for r in STATE_ROWS])
    stmix = sttot / np.maximum(STPOP, 1)[:, None]
    tst = np.array([SI.get(t['st'], -2) for t in teams])
    F2 = F.copy()
    for j in range(NU):
        s0 = S0[j]
        if TB[j] == 0 and OWNB[j] == 0: continue
        mi = INM * min(1.0, POP[j] / PM) * OWNB[j]; ad = ADOPT * (1 - KEEP) * TB[j]
        o = np.where(tst == s0, F[j] ** 2, 0); own = o * F[j].sum() / o.sum() if o.sum() else F[j]
        rp = STPOP[s0] - POP[j]; rest = (sttot[s0] - F[j] * POP[j]) / rp if rp > 0 else F[j]
        F2[j] = (1 - KEEP * TB[j] - mi - ad) * F[j] + KEEP * (B[j] @ stmix) + mi * rest + ad * own
    F2 *= size / (F2 * POP[:, None]).sum(0)
    return F2

def summary(F2):
    U = F2[:NU]; sh = U / U.sum(1, keepdims=True); order = np.argsort(-sh, 1)
    lead = order[:, 0]; marg = sh[np.arange(NU), lead] - sh[np.arange(NU), order[:, 1]]
    usf = (U * POP[:NU, None]).sum(0); n = U.shape[1]
    return sh, order, lead, marg, usf / usf.sum(), np.bincount(lead, minlength=n), np.bincount(lead, weights=POP[:NU], minlength=n)

def where(tid, y):
    """a club's park that season: (lat, lon, state); the latest earlier park with coordinates if that one has none"""
    for s in range(y, y - 30, -1):
        r = SX.get((tid, s)); p = PK.get(r.get('pk')) if r else None
        if p and p.get('ll'): return p['ll'][0], p['ll'][1], p['st']
    return None

# ---- today
YRS = [y for y in range(2015, LAST + 1) if y != 2020]
use = Counter((r['id'], r['pk']) for r in S if 2015 <= r['s'] <= 2024 and r.get('pk'))   # most-used park of 2015-24:
home = {}                                                                                  # Oakland and St. Petersburg,
for (tid, pk), k in use.items():                                                           # not 2025's temporary homes
    if tid not in home or k > use[(tid, home[tid])]: home[tid] = pk
owner = {(r['pk'], r['s']): r['id'] for r in S if r.get('pk') and r['lg'] in ('AL', 'NL', 'FL')}
crowd = defaultdict(lambda: defaultdict(list))                                           # (club, season) home crowds
for y in range(FIRST, LAST + 1):
    for row in csv.reader(open(os.path.join(raw, f'gl1871_{LAST}', f'gl{y}.txt'), encoding='latin1')):
        tid = owner.get((row[16], y))
        if tid and row[17].strip().isdigit() and int(row[17]) > 0: crowd[tid][y].append(int(row[17]))
def q_oct(r): return (1 if r.get('po') else 0) + (1 if r.get('pen') else 0) + (1 if r.get('champ') else 0)
teams = []
for tid, t in TM.items():
    if not t['active']: continue
    p = PK[home[tid]]; lat, lon = p['ll'][0], p['ll'][1]
    att = statistics.median(statistics.mean(crowd[tid][y]) for y in YRS if crowd[tid][y])
    hist = 10.0
    for r in S:
        if r['id'] == tid and q_oct(r):
            q = PK.get(r.get('pk')); far = q and q.get('ll') and miles(q['ll'][0], q['ll'][1], lat, lon) > 75
            hist += q_oct(r) * (1 / 3 if far else 1)
    yv = defaultdict(int)                                 # views a year: the median year, since news spikes
    for k, v in WV[tid]['m'].items():                     # (a World Series, a scandal, a move) come and go
        if tid != 'OAK' or k < '2020': yv[k[:4]] += v      # the Athletics: 2016-19, before the relocation news
    teams.append({'id': tid, 'n': t['nm'], 'c': t['c1'], 'lat': lat, 'lon': lon, 'st': p['st'], 'att': att, 'hist': hist,
                  'wiki': statistics.median(yv.values())})
# TV draw (ratings.json, from Wikipedia's "World Series television ratings", Nielsen figures): how many more households
# watch a World Series with the club in it than the year's trend predicts. It adjusts the index rather than averaging in
# with the rest: a club's fans grow by exp(G x DRAWW x draw), so a +10% draw is about +15% fans. Clubs that haven't played
# one since 1968 (the Mariners) count as average.
# The fit here adds each club's home market (US people near its park that season, as the history's market signal), so the
# draw is interest beyond the home market: crowds and pageviews already count a big city.
import importlib.util
_sp = importlib.util.spec_from_file_location('ratings', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ratings.py'))
RT = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(RT)
RJ = json.load(open(os.path.join(site, 'ratings.json'), encoding='utf8'))
RWS = {int(y): v for y, v in RJ['ws'].items()}
MKT = {}
for y, v in RWS.items():
    for i in v['teams']:
        wh = where(i, y)
        MKT[(i, y)] = math.log(float((POP[:NU] / (1 + (miles(LAT[:NU], LON[:NU], wh[0], wh[1]) / 40.0) ** 3)).sum()))
DRAW, DFIT = RT.draw(RWS, MKT)
print('TV draw: market term', DFIT['market'], 'resid sd', DFIT['resid_sd'], ' '.join(f'{k} {v[0]:+.2f}' for k, v in sorted(DRAW.items(), key=lambda kv: -kv[1][0])))
for t in teams: t['tv'] = DRAW.get(t['id'], [0.0])[0]
SIG, WT = ('wiki', 'att', 'hist'), {'wiki': 2, 'att': 2, 'hist': 0.5}
lg = {k: np.log([t[k] for t in teams]) for k in SIG}
lix = sum(WT[k] * (lg[k] - lg[k].mean()) for k in SIG) / sum(WT.values())
tvd = np.array([t['tv'] for t in teams]); lix0 = lix; lix = lix + DRAWW * (tvd - tvd.mean())
slope = np.polyfit(lg['att'], lg['wiki'], 1)[0]
natz = (lg['wiki'] - lg['wiki'].mean()) - slope * (lg['att'] - lg['att'].mean())
hmax = max(t['hist'] for t in teams)
lam = np.array([min(LAM1, max(LAM0, 0.30 + 0.35 * z), LAMH + (LAM1 - LAMH) * t['hist'] / hmax) for z, t in zip(natz, teams)])
w = np.exp(G * lix); size = w / w.sum()
# a club the World Series draws more viewers for gains those fans as national following, not in its home region (its
# home fans are what they were without the draw); one that draws fewer loses them everywhere alike
w0 = np.exp(G * lix0); size0 = w0 / w0.sum()
lam = np.where(size > size0, np.minimum(0.6, 1 - size0 * (1 - lam) / size), lam)
F2 = model(teams, size, lam, True)
sh, order, lead, marg, usf, led, ledp = summary(F2)
TODAYX = {t['id']: (float(v), t['lat'], t['lon']) for t, v in zip(teams, (lix - lix.mean()) / (lix.std() or 1))}
TOPQ = np.sort(size)[::-1][:round(len(teams) / 4)].sum()   # what the biggest quarter of clubs hold today
outc = {US[j]['f']: [US[j]['pop'], [[int(i), round(float(sh[j, i]) * 100, 1)] for k, i in enumerate(order[j]) if k < 4 or sh[j, i] >= 0.006]] for j in range(NU)}
out_t = [[t['id'], t['n'], t['c'], round(float(np.exp(lix[i])) * 100), round(float(usf[i]) * 100, 2), int(led[i]), int(ledp[i]),
          round(float(lam[i]) * 100), round(t['wiki']), round(t['att']), round(t['hist'] - 10, 1), round(t['lat'], 4), round(t['lon'], 4)]
         for i, t in enumerate(teams)]
for r in sorted(out_t, key=lambda r: -r[4]):
    print(f'{r[0]} share {r[4]:5.2f}% led {r[5]:4d} ({r[6] / 1e6:5.1f}M) nat {r[7]}% wiki {r[8] / 1e6:.2f}M crowd {r[9]} hist {r[10]} pop {r[3]}')

# ---- season by season
def q_season(r): return 3 * bool(r.get('champ')) + bool(r.get('pen')) + 0.4 * bool(r.get('po')) + (r['eloEnd'] - 1500) / 100
def q_recent(r): return ((r['eloEnd'] - 1500) / 100 + 1.5 * bool(r.get('champ')) + 0.5 * bool(r.get('pen'))) if r else 0.0
lgavg = {y: np.mean([np.mean(v[y]) for v in crowd.values() if len(v[y]) >= 10]) for y in range(FIRST, LAST + 1)
         if any(len(v[y]) >= 10 for v in crowd.values())}
def crowd_rel(tid, y):
    v = crowd[tid][y]
    return math.log(np.mean(v) / lgavg[y]) if len(v) >= 10 and y in lgavg else None
def glob(y): return GLOB[2] + (GLOB[3] - GLOB[2]) * min(1.0, max(0.0, (y - GLOB[0]) / (GLOB[1] - GLOB[0])))
def z(v): v = np.asarray(v, float); return (v - v.mean()) / (v.std() or 1)
hist_out = {'f': [c['f'] for c in US], 'y': {}}
GH = None                                                 # one spread for every season, set so the last season's biggest
for y in [LAST] + list(range(FIRST, LAST + 1)):           # quarter of clubs hold what they hold today (TOPQ)
    rows = [r for r in S if r['s'] == y and r['lg'] in ('AL', 'NL', 'FL')]
    tms = []
    for r in rows:
        wh = where(r['id'], y)
        if not wh: print('no park for', r['id'], y); continue
        lat, lon, st = wh
        leg = 0.0
        for s in range(1876, y + 1):
            rr = SX.get((r['id'], s))
            if not rr or rr['lg'] not in ('AL', 'NL', 'FL', 'AA', 'PL', 'UA'): continue
            w2 = where(r['id'], s); k = 1.0 if w2 and miles(w2[0], w2[1], lat, lon) < 50 else 0.3
            leg += k * 0.5 ** ((y - s) / HL) * q_season(rr)
        rec = (3 * q_recent(r) + 2 * q_recent(SX.get((r['id'], y - 1))) + q_recent(SX.get((r['id'], y - 2)))) / 6
        cw = [(wt, crowd_rel(r['id'], s)) for wt, s in ((3, y), (2, y - 1), (1, y - 2))]
        cw = [(wt, v) for wt, v in cw if v is not None]
        tms.append({'id': r['id'], 'lat': lat, 'lon': lon, 'st': st, 'leg': max(0.3, leg + 3), 'rec': rec,
                    'cr': sum(wt * v for wt, v in cw) / sum(wt for wt, _ in cw) if cw else 0.0,
                    'mkt': float((POP / (1 + (miles(LAT, LON, lat, lon) / 40.0) ** 3)).sum())})
    zM, zL, zR, zC = z(np.log([t['mkt'] for t in tms])), z(np.log([t['leg'] for t in tms])), z([t['rec'] for t in tms]), z([t['cr'] for t in tms])
    # today's measured popularity, fading back in time, for a franchise in the same city: fandom is inherited, so it says
    # something about recent decades that winning doesn't (the Cubs' crowds and following through decades of losing)
    wT = WT0 * 0.5 ** ((LAST - y) / HLT)
    zT = np.array([TODAYX[t['id']][0] if t['id'] in TODAYX and miles(TODAYX[t['id']][1], TODAYX[t['id']][2], t['lat'], t['lon']) < 50
                   else 0.0 for t in tms])
    lx = (WM * zM + WL * zL + WR * zR + WC * zC + wT * zT) / (WM + WL + WR + WC + wT)
    if GH is None:
        q = round(len(tms) / 4); lo, hi = 0.05, 10.0
        for _ in range(60):
            g = (lo + hi) / 2; wv = np.exp(g * lx); sz = wv / wv.sum()
            if np.sort(sz)[::-1][:q].sum() < TOPQ: lo = g
            else: hi = g
        GH = g; print('season-by-season spread G', round(GH, 2)); continue
    wv = np.exp(GH * lx); sz = wv / wv.sum()
    lm = np.clip(glob(y) + LR * zR + 0.05 * zL, 0.03, LAMH + (LAM1 - LAMH) * (glob(y) - GLOB[2]) / (GLOB[3] - GLOB[2]))
    lm0 = min(glob(y), float(lm.max()))       # a winner's extra national following adds fans far away; it doesn't take them from home
    sz = sz * (1 - lm0) / (1 - lm); sz = sz / sz.sum()
    F2 = model(tms, sz, lm, y >= SUPER0, y)
    _, _, lead_y, marg_y, usf_y, led_y, ledp_y = summary(F2)
    hist_out['y'][y] = {'t': [[t['id'], round(float(usf_y[i]) * 100, 2), int(led_y[i]), int(ledp_y[i]), round(float(lm[i]) * 100),
                               round(t['lat'], 3), round(t['lon'], 3)] for i, t in enumerate(tms)],
                        'l': ''.join(chr(48 + int(i)) + str(min(9, int(m * 20))) for i, m in zip(lead_y, marg_y))}
    if y % 10 == 0 or y in (1901, 1957, 1958, 1977, LAST):
        top = sorted(hist_out['y'][y]['t'], key=lambda r: -r[1])[:6]
        print(y, ', '.join(f'{r[0]} {r[1]}%/{r[2]}' for r in top))

meta = {'draw': {k: v for k, v in DRAW.items()}, 'drawfit': DFIT, 'DRAWW': DRAWW, 'crowds': [YRS[0], YRS[-1]], 'views': [2016, 2025], 'pop': 2024, 'births': 2024, 'G': G, 'D': D, 'K': K, 'OUT': OUT,
        'OUTC': OUTC, 'FLOOR': FLOOR, 'HC': HC, 'DH': DH, 'D2': D2, 'R2': R2, 'K2': K2, 'LAM': [LAM0, LAM1, LAMH], 'SB': SB,
        'NEAR': NEAR, 'KEEP': KEEP, 'ADOPT': ADOPT, 'INM': INM, 'PM': PM, 'WT': WT, 'SUPER': [SUPER, SUPER0, SW], 'TODAY': [WT0, HLT], 'TV': [TVD, TVF, TV0], 'AAA': [AAW, AAR, AA0], 'RADIO': RADIO, 'first': FIRST,
        'last': LAST, 'HL': HL, 'W': [WM, WL, WR, WC], 'GLOB': GLOB, 'TOPQ': round(float(TOPQ), 3), 'GH': round(float(GH), 2)}
json.dump({'teams': out_t, 'c': outc, 'meta': meta}, open(os.path.join(site, 'fanmap.json'), 'w', encoding='utf8'),
          separators=(',', ':'), sort_keys=True)
json.dump(hist_out, open(os.path.join(site, 'fanhist.json'), 'w', encoding='utf8'), separators=(',', ':'))
T['objects'] = {k: T['objects'][k] for k in ('counties', 'states')}
json.dump(T, open(os.path.join(site, 'counties.json'), 'w', encoding='utf8'), separators=(',', ':'))
