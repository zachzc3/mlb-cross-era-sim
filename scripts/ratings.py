"""World Series TV audiences (US, Nielsen figures as listed on Wikipedia's "World Series television ratings", CC BY-SA).

python -I scripts/ratings.py raw/wiki_ratings/ws.json .  ->  ratings.json
{'ws': {year: {net, teams:[franchise ids, winner first], games, rating, share, viewers (M, series average), g:[viewers per game]}},
 'draw': {id: [effect (log), multiplier, series, last]}, 'fit': {...}}

Draw: how many more (or fewer) households watch when a club is in the World Series than the year's trend and the series'
length predict. log(rating) = a + b*t + c*t^2 + d*(games - 5.5) + draw[team1] + draw[team2], t = (year - 1995) / 30, fitted
by ridge (each club's draw shrunk toward 0 with weight RIDGE), each series weighted by recency (half weight every HALF
years before the last), so a club seen once moves little and one seen often in recent years moves most.
"""
import json, re, sys
import numpy as np

RIDGE, HALF = 1.0, 25.0


def team_ids(site):
    names = {}                                   # name -> [(first, last, id)]: a name can belong to two franchises
    for t in json.load(open(site + '/teams.json', encoding='utf8')):
        for a, b, n in t.get('names', []):
            names.setdefault(n.lower(), []).append((a, b, t['id']))
        names.setdefault(t['nm'].lower(), []).append((0, 9999, t['id']))
    return names


def tid(names, k, y):
    for a, b, i in names.get(k, []):
        if a <= y <= b: return i
    return (names.get(k) or [(0, 0, None)])[0][2]


def cell(c):
    c = re.sub(r'<!--.*?-->', '', c)
    c = c.split('|', 1)[-1] if re.match(r'\s*style=', c) else c          # drop a cell's style
    c = c.replace("'''", '').replace("''", '')
    r = re.match(r'\s*(\d+(?:\.\d+)?)(?:\s*/\s*(\d+))?', c)
    v = re.search(r'(\d+(?:\.\d+)?)\s*M\s*(?:<br\s*/?>)?\s*viewers', c)
    return (float(r.group(1)) if r else None, int(r.group(2)) if r and r.group(2) else None, float(v.group(1)) if v else None)


def parse(text, names):
    i = text.find('! width="30"| Year'); body = text[i: text.find('\n|}', i)]
    out = {}
    for row in body.split('\n|-')[1:]:
        y = re.search(r'\[\[(\d{4}) World Series', row)
        if not y: continue
        y = int(y.group(1))
        row = re.sub(r'<ref[^>]*/>|<ref.*?</ref>', '', row, flags=re.S)
        lines = [l for l in row.split('\n')[1:] if l.strip().startswith('|')]
        if len(lines) < 4: continue                              # 1994: cancelled by the strike
        net = re.sub(r'\[\[[^|\]]*\|([^\]]*)\]\]', r'\1', lines[1][1:]).replace('[[', '').replace(']]', '').strip()
        teams, wins = [], []
        for m in re.finditer(r'\[\[\d{4} ([^|\]]+?) season(?:\|[^\]]*)?\]\]\s*(\d)', lines[2]):
            i2 = tid(names, m.group(1).strip().lower(), y)
            if i2: teams.append(i2); wins.append(int(m.group(2)))
        cells = [cell(l[1:]) for l in lines[3:]]
        if not cells or len(teams) != 2: print('skipped', y, lines[2][:80]); continue
        if wins[1] > wins[0]: teams.reverse(); wins.reverse()
        avg = cells[0]
        out[y] = dict(net=net, teams=teams, games=sum(wins), rating=avg[0], share=avg[1], viewers=avg[2],
                      g=[c[2] for c in cells[1:] if c[2]])
    return out


def draw(R, mkt=None):
    """mkt: optional {(id, year): log home market (US people near the park)}, added as a term so a club's draw is what it
    brings beyond its home market (the fan map passes it; the raw draw in ratings.json has none)"""
    yrs = [y for y in sorted(R) if R[y]['rating'] and R[y]['rating'] > 0]
    ids = sorted({i for y in yrs for i in R[y]['teams']})
    last = max(yrs); n0 = 5 if mkt else 4
    if mkt: mm = np.mean([mkt[(i, y)] for y in yrs for i in R[y]['teams']])
    X = np.zeros((len(yrs), n0 + len(ids))); yv = np.zeros(len(yrs)); w = np.zeros(len(yrs))
    for k, y in enumerate(yrs):
        t = (y - 1995) / 30
        X[k, :4] = [1, t, t * t, R[y]['games'] - 5.5]
        if mkt: X[k, 4] = sum(mkt[(i, y)] - mm for i in R[y]['teams'])
        for i in R[y]['teams']: X[k, n0 + ids.index(i)] = 1
        yv[k] = np.log(R[y]['rating']); w[k] = 0.5 ** ((last - y) / HALF)
    P = np.diag([0] * n0 + [RIDGE] * len(ids))
    W = np.diag(w)
    b = np.linalg.solve(X.T @ W @ X + P, X.T @ W @ yv)
    eff = b[n0:] - np.average(b[n0:])
    res = yv - X @ b
    out = {i: [round(float(e), 3), round(float(np.exp(e)), 3), sum(i in R[y]['teams'] for y in yrs),
               max(y for y in yrs if i in R[y]['teams'])] for i, e in zip(ids, eff)}
    fit = {'coef': [round(float(c), 4) for c in b[:n0]], 'resid_sd': round(float(np.sqrt(np.average(res ** 2, weights=w))), 3),
           'ridge': RIDGE, 'half': HALF, 'years': [yrs[0], last],
           'market': round(float(b[4]), 3) if mkt else None,
           'trend': {y: round(float(np.exp(b[0] + b[1] * ((y - 1995) / 30) + b[2] * ((y - 1995) / 30) ** 2)), 2) for y in range(yrs[0], max(R) + 1)}}
    return out, fit


if __name__ == '__main__':
    raw, site = sys.argv[1], sys.argv[2]
    R = parse(json.load(open(raw, encoding='utf8'))['parse']['wikitext'], team_ids(site))
    D, F = draw(R)
    json.dump({'ws': {y: R[y] for y in sorted(R)}, 'draw': D, 'fit': F}, open(site + '/ratings.json', 'w', encoding='utf8'), separators=(',', ':'))
    print(len(R), 'series; fit', F['coef'], 'resid sd', F['resid_sd'])
    for i, v in sorted(D.items(), key=lambda kv: -kv[1][0]): print(i, v)
