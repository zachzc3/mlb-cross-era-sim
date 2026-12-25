"""Find coordinates for every ballpark in parks.json from Wikipedia (CC BY-SA), and write scripts/park_coords.json.

python -I scripts/geo.py . raw/wiki

Wikipedia API etiquette: one request at a time, 25 titles per request, a generic User-Agent, a pause between requests.
Raw API answers are cached in raw/wiki/ so a rerun asks only for what's new.

For each park, titles are tried in order (its name, the name without a Roman numeral, "Name (City)", other names...);
the first article with coordinates within 40 km of the park's city is taken. Parks with no match, and parks with
fewer than 10 home games, are placed at their city's coordinates and marked approximate. MANUAL overrides win.
"""
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

STATES = {'AL': 'Alabama', 'AR': 'Arkansas', 'AZ': 'Arizona', 'CA': 'California', 'CO': 'Colorado', 'CT': 'Connecticut',
          'DC': 'D.C.', 'DE': 'Delaware', 'FL': 'Florida', 'GA': 'Georgia', 'IA': 'Iowa', 'IL': 'Illinois', 'IN': 'Indiana',
          'KS': 'Kansas', 'KY': 'Kentucky', 'LA': 'Louisiana', 'MA': 'Massachusetts', 'MD': 'Maryland', 'MI': 'Michigan',
          'MN': 'Minnesota', 'MO': 'Missouri', 'MS': 'Mississippi', 'NC': 'North Carolina', 'ND': 'North Dakota',
          'NE': 'Nebraska', 'NJ': 'New Jersey', 'NV': 'Nevada', 'NY': 'New York', 'OH': 'Ohio', 'OK': 'Oklahoma',
          'PA': 'Pennsylvania', 'RI': 'Rhode Island', 'TN': 'Tennessee', 'TX': 'Texas', 'VA': 'Virginia', 'WA': 'Washington',
          'WI': 'Wisconsin', 'WV': 'West Virginia', 'PR': 'Puerto Rico', 'ONT': 'Ontario', 'ON': 'Ontario', 'QUE': 'Quebec',
          'MAN': 'Manitoba', 'SAS': 'Saskatchewan'}
UA = 'baseball-history-site/1.0'
API = 'https://en.wikipedia.org/w/api.php'

# park id -> Wikipedia title, where the automatic search picks the wrong article or none
MANUAL = {'LAS02': 'Las Vegas Ballpark', 'BAL07': 'Union Park (Baltimore)', 'NYC03': 'Polo Grounds', 'NYC04': 'Polo Grounds', 'ARL03': 'Globe Life Field',
          'CHI02': '23rd Street Grounds', 'JKV01': 'Durkee Field', 'DAL01': 'Burnett Field', 'GEA01': 'Geauga Lake (amusement park)'}
# park id -> city article, where Retrosheet's city is misspelt or missing
CITY_FIX = {'YOU01': 'Youngstown, Ohio'}


def fetch(titles, cache):
    out = {}
    todo = [t for t in titles if t not in cache]
    for i in range(0, len(todo), 25):
        chunk = todo[i:i + 25]
        q = urllib.parse.urlencode({'action': 'query', 'prop': 'coordinates', 'redirects': 1, 'format': 'json',
                                    'formatversion': 2, 'colimit': 'max', 'titles': '|'.join(chunk)})
        req = urllib.request.Request(API + '?' + q, headers={'User-Agent': UA})
        for attempt in range(6):
            try:
                data = json.load(urllib.request.urlopen(req, timeout=30))
                break
            except urllib.error.HTTPError as e:
                if e.code != 429 or attempt == 5:
                    raise
                wait = int(e.headers.get('Retry-After') or 0) or 10 * 2 ** attempt
                print(f'429, waiting {wait}s')
                time.sleep(wait)
        qd = data.get('query', {})
        alias = {}
        for k in ('normalized', 'redirects'):
            for x in qd.get(k, []):
                alias[x['from']] = x['to']
        pages = {p['title']: p for p in qd.get('pages', [])}
        for t in chunk:
            u = t
            for _ in range(3):
                u = alias.get(u, u)
            p = pages.get(u)
            c = p.get('coordinates') if p and not p.get('missing') else None
            cache[t] = [u, c[0]['lat'], c[0]['lon']] if c else [u, None, None]
        time.sleep(1)
    for t in titles:
        out[t] = cache[t]
    return out


def km(a, b):
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def city_title(p):
    if p['id'] in CITY_FIX:
        return CITY_FIX[p['id']]
    st = STATES.get(p['st'], p['st'])
    if p['st'] == 'DC':
        return 'Washington, D.C.'
    return f"{p['city']}, {st}" if st else p['city']


def candidates(p):
    names = [p['nm']] + p['aka']
    out = []
    city = p['city']
    for n in names:
        n = n.strip()
        base = re.sub(r'\s+(I|II|III|IV|V|VI)$', '', n)
        for t in (n, base, f'{base} ({city})', f"{base} ({city_title(p).split(', ')[-1]})", f'{base} ({city}, {STATES.get(p["st"], "")})'):
            if t and t not in out:
                out.append(t)
    return out


def main(site, wiki):
    os.makedirs(wiki, exist_ok=True)
    cpath = os.path.join(wiki, 'coords_cache.json')
    cache = json.load(open(cpath, encoding='utf8')) if os.path.exists(cpath) else {}
    parks = json.load(open(os.path.join(site, 'parks.json'), encoding='utf8'))
    cities = fetch(sorted({city_title(p) for p in parks}), cache)
    json.dump(cache, open(cpath, 'w', encoding='utf8'), ensure_ascii=False)
    want = [p for p in parks if p['g'] >= 10 and p['id'] not in MANUAL]
    allc = sorted({t for p in want for t in candidates(p)} | {t for t in MANUAL.values()})
    found = fetch(allc, cache)
    json.dump(cache, open(cpath, 'w', encoding='utf8'), ensure_ascii=False)
    res, miss = {}, []
    for p in parks:
        c = cities[city_title(p)]
        cc = (c[1], c[2]) if c[1] is not None else None
        hit = None
        if p['id'] in MANUAL:
            f = found[MANUAL[p['id']]]
            hit = f if f[1] is not None else None
        elif p['g'] >= 10:
            for t in candidates(p):
                f = found[t]
                if f[1] is not None and cc and km(cc, (f[1], f[2])) < 40:
                    hit = f
                    break
        if hit:
            res[p['id']] = [round(hit[1], 4), round(hit[2], 4), hit[0], 1]
        elif cc:
            res[p['id']] = [round(cc[0], 4), round(cc[1], 4), c[0], 0]
            if p['g'] >= 10:
                miss.append((p['id'], p['nm'], p['city'], p['g']))
        else:
            miss.append((p['id'], p['nm'], p['city'], p['g'], 'NO CITY: left off the map'))
    json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'park_coords.json'), 'w', encoding='utf8'),
              ensure_ascii=False, indent=0)
    print(f'{sum(v[3] for v in res.values())} parks placed from their own article, {sum(1 - v[3] for v in res.values())} at their city')
    for m in sorted(miss, key=lambda m: -m[3]):
        print('approximate:', *m)


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
