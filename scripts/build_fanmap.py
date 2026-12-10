"""A modeled map of MLB fan bases, county by county (an estimate, not a survey). Built like the Cross-Era College
Football Simulator's fan map, with baseball's signals.
Usage: python -I build_fanmap.py <site_dir> <raw_dir> <wiki_views.json> <county_births.json>
Reads from raw_dir: census/counties-10m.json (us-atlas 3, ISC; Census cartographic boundaries), census/co-est2024-alldata.csv
(Census Bureau county population estimates, July 2024, public domain) and gl1871_2025/gl20*.txt (Retrosheet game logs, for
home crowds). From site_dir: seasons.json, parks.json, teams.json.
SIZE: each of the 30 clubs gets a popularity index, a weighted geometric mean of three signals against the average club:
English Wikipedia pageviews of its article (the median year of 2016-2025, the Athletics' of 2016-19 before the
relocation news; counted double; wiki_views.json from fetch_wiki_views.py, CC0), its
median season home crowd (2015-2025 without 2020, counted double) and its postseason history (postseason appearances,
pennants and titles, every season, plus 10; seasons in another city count a third; counted half: fandom is passed down,
but winning can outrun a fan base). Its share of fans is the index to the power G.
SPREAD: a club's fans split between a national following and a local base. The local base spreads by population times
    1 / (1 + (miles / D')^K)   (distance counted as at least FLOOR miles; D' = D x (fan share / average share)^SB, never
    under D: a big club's local base reaches further)
plus a home core (HC of the local base, within about DH miles of the park), times OUT outside the club's state (none
within NEAR[0] miles of the park, fading to the full OUT by NEAR[1]: New Jersey for the Yankees, Kentucky for the Reds)
and OUTC across the Canadian border either way. The national following spreads by population times
1 / (1 + (miles / d2)^K2), d2 from D2 to D2 x R2 the more national the club. How national: Wikipedia interest beyond what
its home crowds predict (least-squares residual of log views on log crowd), 0.30 + 0.35 x that, between LAM0 and LAM1,
at most LAMH + (LAM1 - LAMH) x postseason history / the most. Canada is modeled as 17 regions (2021 Census populations,
Statistics Canada, rounded) so the Blue Jays' fans aren't all placed in upstate New York; they aren't drawn.
TRANSPLANTS: KEEP of a county's residents born in another state keep that state's fan mix; people born abroad take up
the local mix; ADOPT of the transplants who drop their old team take up the local mix's in-state clubs; INM x min(1,
people / PM) of residents born in the state bring the rest of the state's mix (county_births.json, 2024 ACS microdata;
built by build_county_births.py for the college football site). Every club then keeps its size.
Writes fanmap.json: {"teams": [[id, name, color, popularity x100, share of US fans %, counties led, people in counties
led, national %, Wikipedia views a year, median crowd, history points, park lat, park lon], ...],
"c": {fips: [population, [[team index, share %], ...]]}, "meta": {...}} and counties.json (counties and states only).
"""
import csv, glob, json, math, os, statistics, sys
from collections import Counter, defaultdict

site, raw, wiki_p, births_p = sys.argv[1:5]
D, K, OUT, OUTC, FLOOR = 100.0, 3.5, 0.6, 0.3, 25.0
HC, DH = 0.15, 8.0
D2, R2, K2 = 400.0, 6.0, 1.5
LAM0, LAM1, LAMH = 0.10, 0.40, 0.15
SB, G = 0.25, 1.5
NEAR = (40.0, 100.0)
KEEP, ADOPT, INM, PM = 0.6, 0.5, 0.3, 1e6
# Settings were checked (not fitted) against the leaders of 74 counties where the New York Times' 2014 Facebook map, Matt
# Sorenson's follower map and Vivid Seats' county map agree; those maps are not inputs. 67 match; the misses are the
# smaller club of a shared market (Queens for the Mets, Orange County for the Angels), Des Moines, Boise, Anchorage,
# New Orleans and Fresno.
SUPER = 1.6     # the Braves (TBS) and Cubs (WGN) were on national cable superstations for decades: a wider region
tid_super = lambda t: t['id'] in ('ATL', 'CHC')
for _k in ('SUPER', 'D', 'K', 'OUT', 'OUTC', 'FLOOR', 'HC', 'DH', 'D2', 'R2', 'K2', 'LAM0', 'LAM1', 'LAMH', 'SB', 'G', 'KEEP', 'ADOPT', 'INM', 'PM'):
    if os.environ.get('FM_' + _k): globals()[_k] = float(os.environ['FM_' + _k])   # FM_<name>=value, for tuning

def miles(a1, o1, a2, o2):
    p1, p2 = math.radians(a1), math.radians(a2); dp = p2 - p1; dl = math.radians(o2 - o1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 3958.8 * 2 * math.asin(math.sqrt(h))

TEAMS = [t for t in json.load(open(os.path.join(site, 'teams.json'), encoding='utf8')) if t['active']]
S = json.load(open(os.path.join(site, 'seasons.json'), encoding='utf8'))
PK = {p['id']: p for p in json.load(open(os.path.join(site, 'parks.json'), encoding='utf8'))}
WV = json.load(open(wiki_p, encoding='utf8'))
YRS = [y for y in range(2015, 2026) if y != 2020]
# where each club plays: its most-used home park of 2015-2024 (the Athletics' Oakland and the Rays' St. Petersburg,
# not 2025's temporary homes). Park state from parks.json.
use = Counter((r['id'], r['pk']) for r in S if 2015 <= r['s'] <= 2024 and r.get('pk'))
home = {}
for (tid, pk), n in use.items():
    if tid not in home or n > use[(tid, home[tid])]: home[tid] = pk
# home crowds from the game logs: (park, season) -> club, then each season's average crowd
owner = {}
for r in S:
    if r.get('pk') and r['s'] in YRS: owner[(r['pk'], r['s'])] = r['id']
crowd = defaultdict(lambda: defaultdict(list))
for y in YRS:
    for row in csv.reader(open(os.path.join(raw, 'gl1871_2025', f'gl{y}.txt'), encoding='latin1')):
        tid = owner.get((row[16], y))
        if tid and row[17].strip().isdigit() and int(row[17]) > 0: crowd[tid][y].append(int(row[17]))
teams = []
for t in TEAMS:
    tid = t['id']; p = PK[home[tid]]; lat, lon = p['ll'][0], p['ll'][1]
    att = statistics.median(statistics.mean(v) for v in crowd[tid].values())
    hist = 10.0
    for r in S:
        if r['id'] != tid: continue
        pts = (1 if r.get('po') else 0) + (1 if r.get('pen') else 0) + (1 if r.get('champ') else 0)
        if not pts: continue
        q = PK.get(r.get('pk')); far = q and q.get('ll') and miles(q['ll'][0], q['ll'][1], lat, lon) > 75
        hist += pts * (1 / 3 if far else 1)
    yv = defaultdict(int)                                 # views a year: the median year, since news spikes
    for k, v in WV[tid]['m'].items():                     # (a World Series, a scandal, a move) come and go
        if tid != 'OAK' or k < '2020': yv[k[:4]] += v      # the Athletics: 2016-19, before the relocation news
    wiki = statistics.median(yv.values())
    teams.append({'id': tid, 'n': t['nm'], 'c': t['c1'], 'lat': lat, 'lon': lon, 'st': p['st'], 'att': att, 'hist': hist, 'wiki': wiki})
SIG, WT = ('wiki', 'att', 'hist'), {'wiki': 2, 'att': 2, 'hist': 0.5}
lg = {k: [math.log(t[k]) for t in teams] for k in SIG}
mu = {k: sum(v) / len(v) for k, v in lg.items()}
for i, t in enumerate(teams): t['pop_ix'] = math.exp(sum(WT[k] * (lg[k][i] - mu[k]) for k in SIG) / sum(WT.values()))
mx, my = mu['att'], mu['wiki']
slope = sum((lg['att'][i] - mx) * (lg['wiki'][i] - my) for i in range(len(teams))) / sum((x - mx) ** 2 for x in lg['att'])
hmax = max(t['hist'] for t in teams)
for i, t in enumerate(teams):
    t['natz'] = lg['wiki'][i] - my - slope * (lg['att'][i] - mx)
    t['lam'] = min(LAM1, max(LAM0, 0.30 + 0.35 * t['natz']), LAMH + (LAM1 - LAMH) * t['hist'] / hmax)
    t['d2'] = D2 * R2 ** ((t['lam'] - LAM0) / (LAM1 - LAM0))
w = [t['pop_ix'] ** G for t in teams]
for t, x in zip(teams, w): t['size'] = x / sum(w)

# counties: centers from the topology (mean of outline points), July 2024 populations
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
for c in counties:                                   # Alaska's Valdez-Cordova split in 2019
    if c['f'] == '02261' and c['pop'] is None: c['pop'] = pops.get('02063', 0) + pops.get('02066', 0)
miss = [c['f'] for c in counties if c['pop'] is None and c['st']]
if miss: print('no population for', len(miss), 'counties, e.g.', miss[:5])
US = [c for c in counties if c['st'] and c['pop']]
# Canada, 17 regions: 2021 Census populations (Statistics Canada, rounded), placed at their main city or middle
CANADA = [('Toronto', 6202000, 43.70, -79.40), ('Hamilton-Niagara', 1250000, 43.15, -79.6), ('Kitchener-London-Windsor', 1500000, 42.95, -81.3),
          ('Ottawa', 1070000, 45.35, -75.75), ('Eastern Ontario', 900000, 44.4, -77.0), ('Central Ontario', 2300000, 44.6, -79.6),
          ('Northern Ontario', 800000, 47.5, -81.5), ('Montreal', 4292000, 45.50, -73.60), ('Gatineau', 420000, 45.48, -75.70),
          ('Rest of Quebec', 3790000, 46.8, -71.6), ('Vancouver', 2643000, 49.25, -123.0), ('Rest of British Columbia', 2357000, 49.9, -119.5),
          ('Calgary', 1481000, 51.05, -114.07), ('Edmonton', 1418000, 53.55, -113.5), ('Rest of Alberta', 1363000, 52.3, -113.8),
          ('Prairies', 2470000, 50.4, -102.0), ('Atlantic Canada', 2410000, 45.6, -63.8)]
CA = [{'f': 'CA-' + n, 'lat': la, 'lon': lo, 'st': 'CAN', 'pop': p} for n, p, la, lo in CANADA]
ALL = US + CA

loc_w, nat_w = [], []
avg = 1 / len(teams)
for t in teams:
    dl = D * max(1.0, (t['size'] / avg) ** SB) * (SUPER if tid_super(t) else 1)
    row, rowh, row2 = [], [], []
    tcan = t['st'] in ('ON', 'ONT')
    for c in ALL:
        d0 = miles(c['lat'], c['lon'], t['lat'], t['lon']); d = max(FLOOR, d0)
        if (c['st'] == 'CAN') != tcan: f = OUTC                     # across the border
        elif tcan or c['st'] == t['st']: f = 1.0
        else: f = OUT + (1 - OUT) * min(1.0, max(0.0, (NEAR[1] - d0) / (NEAR[1] - NEAR[0])))   # near the park a state line matters less
        row.append(f / (1 + (d / dl) ** K)); rowh.append(f / (1 + (max(5.0, d0) / DH) ** 3))
        row2.append((OUTC if (c['st'] == 'CAN') != tcan else 1) / (1 + (d / t['d2']) ** K2))
    den = sum(x * c['pop'] for x, c in zip(row, ALL)); denh = sum(x * c['pop'] for x, c in zip(rowh, ALL)); den2 = sum(x * c['pop'] for x, c in zip(row2, ALL))
    loc_w.append([(1 - HC) * a / den + HC * b / denh for a, b in zip(row, rowh)]); nat_w.append([x / den2 for x in row2])
F = [[t['size'] * (t['lam'] * nat_w[i][j] + (1 - t['lam']) * loc_w[i][j]) for i, t in enumerate(teams)] for j in range(len(ALL))]
# transplants
BIRTHS = json.load(open(births_p))
SI = {a: i for i, a in enumerate(ABBR2)}
sttot = {}
for j, c in enumerate(US):
    s0 = SI.get(c['st']); m = sttot.setdefault(s0, [0.0] * (len(teams) + 1))
    for i in range(len(teams)): m[i] += F[j][i] * c['pop']
    m[-1] += c['pop']
stmix = {k: [x / v[-1] for x in v[:-1]] for k, v in sttot.items() if v[-1]}
F2 = []
for j, c in enumerate(ALL):
    s0 = SI.get(c['st']); bm = BIRTHS.get(c['f'])
    if not bm or s0 is None: F2.append(F[j]); continue
    other = [(b, x) for b, x in bm if b < 51 and b != s0 and b in stmix]; tb = sum(x for _, x in other)
    mi = INM * min(1.0, c['pop'] / PM) * sum(x for b, x in bm if b == s0)
    ad = ADOPT * (1 - KEEP) * tb
    own = [F[j][i] ** 2 if t['st'] == c['st'] else 0 for i, t in enumerate(teams)]
    so = sum(own); own = [x * sum(F[j]) / so for x in own] if so else F[j]
    rp = sttot[s0][-1] - c['pop']
    rest = [(sttot[s0][i] - F[j][i] * c['pop']) / rp for i in range(len(teams))] if rp > 0 else F[j]
    F2.append([(1 - KEEP * tb - mi - ad) * F[j][i] + KEEP * sum(x * stmix[b][i] for b, x in other) + mi * rest[i] + ad * own[i]
               for i in range(len(teams))])
for i, t in enumerate(teams):                        # each club keeps its size: transplants move fans, they don't add any
    tot = sum(F2[j][i] * c['pop'] for j, c in enumerate(ALL)); k = t['size'] / tot
    for j in range(len(ALL)): F2[j][i] *= k
led = [0] * len(teams); ledpop = [0] * len(teams); usf = [0.0] * len(teams); outc = {}
for j, c in enumerate(ALL):
    f = F2[j]; tot = sum(f); sh = sorted(((x / tot, i) for i, x in enumerate(f)), reverse=True)
    if c['st'] == 'CAN':
        if os.environ.get('FM_CAN'): print(c['f'], ', '.join(f'{teams[i]["id"]} {x:.0%}' for x, i in sh[:3]))
        continue
    for i in range(len(teams)): usf[i] += f[i] * c['pop']
    led[sh[0][1]] += 1; ledpop[sh[0][1]] += c['pop']
    outc[c['f']] = [c['pop'], [[i, round(x * 100, 1)] for k, (x, i) in enumerate(sh) if k < 4 or x >= 0.006]]
ust = sum(usf)
out_t = [[t['id'], t['n'], t['c'], round(t['pop_ix'] * 100), round(usf[i] / ust * 100, 2), led[i], ledpop[i], round(t['lam'] * 100),
          round(t['wiki']), round(t['att']), round(t['hist'] - 10, 1), round(t['lat'], 4), round(t['lon'], 4)] for i, t in enumerate(teams)]
json.dump({'teams': out_t, 'c': outc, 'meta': {'crowds': [YRS[0], YRS[-1]], 'views': [2016, 2025], 'pop': 2024, 'births': 2024,
           'G': G, 'D': D, 'K': K, 'OUT': OUT, 'OUTC': OUTC, 'FLOOR': FLOOR, 'HC': HC, 'DH': DH, 'D2': D2, 'R2': R2, 'K2': K2,
           'LAM': [LAM0, LAM1, LAMH], 'SB': SB, 'NEAR': NEAR, 'KEEP': KEEP, 'ADOPT': ADOPT, 'INM': INM, 'PM': PM, 'WT': WT}},
          open(os.path.join(site, 'fanmap.json'), 'w', encoding='utf8'), separators=(',', ':'), sort_keys=True)
T['objects'] = {k: T['objects'][k] for k in ('counties', 'states')}
json.dump(T, open(os.path.join(site, 'counties.json'), 'w', encoding='utf8'), separators=(',', ':'))
for r in sorted(out_t, key=lambda r: -r[4]):
    print(f'{r[0]} share {r[4]:5.2f}% led {r[5]:4d} ({r[6] / 1e6:5.1f}M) nat {r[7]}% wiki {r[8] / 1e6:.2f}M crowd {r[9]} hist {r[10]} pop {r[3]}')
