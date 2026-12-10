"""Where each county's residents were born, for the fan map's transplants (build_fanmap.py).
Usage: python build_county_births.py <census.key file> <2020_Census_Tract_to_2020_PUMA.txt> <cache dir> <out.json> [ACS year]
Census Bureau data, public domain:
- ACS 1-year public use microdata (default 2024): every sampled person's place of birth (POBP) and Public Use Microdata
  Area (PUMA, areas of about 100,000 people), weighted by PWGTP; one API request per state.
- 2020 Census tract populations (P1_001N, one request per state) and the tract-to-PUMA relationship file, to split each
  PUMA's people among the counties it covers.
Writes {county FIPS: [[birthplace, share of residents], ...]}, birthplace = 0-50 a state (alphabetical / FIPS order, DC
included) or 52 abroad and U.S. territories; shares under 0.2% are dropped.
"""
import csv, json, os, sys, time, urllib.parse, urllib.request

keyp, relp, cache, outp = sys.argv[1:5]
Y = sys.argv[5] if len(sys.argv) > 5 else '2024'
KEY = open(keyp).read().strip()
UA = 'cfb-sim-data-builder/1.0 (personal research script; one request at a time)'
FIPS = [1, 2, 4, 5, 6, 8, 9, 10, 11, 12, 13, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34,
        35, 36, 37, 38, 39, 40, 41, 42, 44, 45, 46, 47, 48, 49, 50, 51, 53, 54, 55, 56]
IX = {f: i for i, f in enumerate(FIPS)}
os.makedirs(cache, exist_ok=True)

def api(url, name):
    p = os.path.join(cache, name)
    if os.path.exists(p): return json.load(open(p))
    for attempt in range(4):
        try:
            d = json.load(urllib.request.urlopen(urllib.request.Request(url + '&key=' + urllib.parse.quote(KEY),
                                                                        headers={'User-Agent': UA}), timeout=300))
            json.dump(d, open(p, 'w')); time.sleep(2); return d
        except Exception as e:
            print('retry', name, str(e)[:100]); time.sleep(10)
    raise SystemExit('failed: ' + name)

# tract -> PUMA, and tract populations: each PUMA's people by county
rel = {}
with open(relp, encoding='utf-8-sig') as f:
    for r in csv.DictReader(f): rel[r['STATEFP'] + r['COUNTYFP'] + r['TRACTCE']] = r['STATEFP'] + r['PUMA5CE']
puma_cty = {}                                      # PUMA -> {county: people}
for st in FIPS:
    d = api(f'https://api.census.gov/data/2020/dec/pl?get=P1_001N&for=tract:*&in=state:{st:02d}', f'tracts_{st:02d}.json')
    for pop, s, c, t in d[1:]:
        pu = rel.get(s + c + t)
        if pu: puma_cty.setdefault(pu, {}); puma_cty[pu][s + c] = puma_cty[pu].get(s + c, 0) + int(pop)
print(len(puma_cty), 'PUMAs')

def pob(p):
    if p in IX: return IX[p]
    if 60 <= p <= 78 or p >= 100: return 52
    return None

cty = {}                                           # county -> {birthplace: people}
for st in FIPS:
    d = api(f'https://api.census.gov/data/{Y}/acs/acs1/pums?get=PWGTP,POBP,PUMA&for=state:{st:02d}', f'pums{Y}_{st:02d}.json')
    h = d[0]; iw, ip, iu = h.index('PWGTP'), h.index('POBP'), h.index('PUMA')
    pm = {}
    for r in d[1:]:
        b = pob(int(r[ip]))
        if b is None: continue
        k = f'{st:02d}' + r[iu].zfill(5); pm.setdefault(k, {}); pm[k][b] = pm[k].get(b, 0) + int(r[iw])
    for pu, mix in pm.items():
        cs = puma_cty.get(pu)
        if not cs: print('no counties for PUMA', pu); continue
        tot = sum(cs.values())
        for c, n in cs.items():                    # a PUMA's birthplace mix goes to its counties by their share of its people
            w = n / tot; cty.setdefault(c, {})
            for b, v in mix.items(): cty[c][b] = cty[c].get(b, 0) + v * w
    print(st, len(d) - 1, 'people sampled')
out = {}
for c, m in cty.items():
    t = sum(m.values())
    out[c] = sorted(([b, round(v / t, 4)] for b, v in m.items() if v / t >= 0.002), key=lambda x: -x[1])
json.dump(out, open(outp, 'w'), separators=(',', ':'))
print(len(out), 'counties')
