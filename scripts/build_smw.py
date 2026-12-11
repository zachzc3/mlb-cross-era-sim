"""MLB TV audiences from Sports Media Watch's "MLB Ratings" posts (raw/smw/posts.jsonl, from fetch_smw.py).

python -I scripts/build_smw.py [--debug]

Reads each sentence that says an event "averaged" (or "drew", "had", "scored") an audience, and takes the first figure
after that verb: "The four-game Brewers-Dodgers NLCS averaged 7.53 million viewers". What the sentence is about (the
words before the verb) says the event:
  asg / hrd           All-Star Game / Home Run Derby
  ws, alcs, nlcs      a whole series (no "Game N"), or one game of it ("Game 4 ... averaged")
  alds, nlds, wc, ps  Division Series, Wild Card round, the whole postseason
  game                a regular-season game named by its two teams ("Yankees-Phillies") with a network
A sentence about another year (a different four-digit year, "last year", "a year ago"), a comparison or a peak,
another sport or an add-on (pregame, Spanish-language, streaming-only) is skipped. Figures are viewers in millions
("7.53 million", "7.53M", "814,000"); a household rating given with them ("a 5.0 rating and 8.14 million") is kept.
When posts give one event different figures, the value most of them agree on (within 3%) wins; ties go to the later
post (final figures replace fast nationals). Each figure is credited to the earliest post giving it.

Game rows of SMW's two history tables (every World Series game since 1972, every LCS game 2002-19; raw/smw/pages,
from fetch_smw.py) come first; a series average is their mean when every game is there. Articles fill the rest.

Writes smw.json: {e: [[season, kind, series game or 0, team ids (a series: winner first, from series.json), viewers M, rating or null, network, date (game date for table rows, else
                  the article's), source]],
                  a: [[date, title, url]]}
"""
import html
import json
import os
import re
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEBUG = '--debug' in sys.argv

NICK = {
    'Diamondbacks': 'ARI', 'D-backs': 'ARI', 'Athletics': 'OAK', "A's": 'OAK', 'Braves': 'ATL', 'Orioles': 'BAL',
    'Red Sox': 'BOS', 'Cubs': 'CHC', 'White Sox': 'CHW', 'Reds': 'CIN', 'Guardians': 'CLE', 'Indians': 'CLE',
    'Rockies': 'COL', 'Tigers': 'DET', 'Astros': 'HOU', 'Royals': 'KCR', 'Angels': 'ANA', 'Dodgers': 'LAD',
    'Marlins': 'FLA', 'Brewers': 'MIL', 'Twins': 'MIN', 'Mets': 'NYM', 'Yankees': 'NYY', 'Phillies': 'PHI',
    'Pirates': 'PIT', 'Padres': 'SDP', 'Giants': 'SFG', 'Mariners': 'SEA', 'Cardinals': 'STL', 'Rays': 'TBD',
    'Rangers': 'TEX', 'Blue Jays': 'TOR', 'Jays': 'TOR', 'Nationals': 'WSN',
}
NETS = ['FS1', 'ESPN2', 'Fox Deportes', 'FOX', 'Fox', 'TBS', 'ESPN', 'MLB Network', 'NBC', 'Peacock', 'Netflix', 'Apple TV',
        'Apple', 'Prime Video', 'YouTube', 'truTV', 'Roku', 'ABC', 'CBS']


def team_ids():
    t = json.load(open(os.path.join(ROOT, 'teams.json'), encoding='utf8'))
    ids = {x['id'] for x in t}
    bad = {v for v in NICK.values() if v not in ids}
    if bad:
        raise SystemExit(f'unknown team ids {bad}')


NICK_RE = '|'.join(sorted((re.escape(k) for k in NICK), key=len, reverse=True))
PAIR = re.compile(rf"\b({NICK_RE})\s*(?:-|–|/| vs\.? | at )\s*({NICK_RE})\b")
VERB = re.compile(r'\b(averaged|drew|draws|had|scored|delivered|posted|finished with|was watched by)\b')
FIG = re.compile(r'(?:(?:a|an)\s+(\d{1,2}\.\d)\s*(?:U\.S\.\s*|household\s*|national\s*|final\s*|fast[- ]national\s*|preliminary\s*|overnight\s*)?(?:rating\s*)?(?:,|and|/)\s*)?'
                 r'(\d{1,3}(?:\.\d{1,3})?\s*(?:million|M)\b|\d{3},\d{3}\b)')
OTHER_YEAR = re.compile(r"\b(last year|a year ago|previous year|year before|last season|two years ago|"
                        r"since|record|compared|than|from|prior|ago|previous|peak|peaked|quarter-hour|pregame|"
                        r"postgame|Deportes|Spanish|altcast|stream(?:ing)? only|NBA|NFL|NHL|WNBA|college|Pro Bowl|"
                        r"Olympics|golf|Masters|soccer|World Cup|NASCAR|Kentucky Derby|Selection Show|halftime|"
                        r"Little League|demo|18-49|18-34|adults)\b", re.I)
FLOOR = {'asg': 4, 'hrd': 2, 'ws': 5, 'alcs': 1.5, 'nlcs': 1.5, 'alds': 0.8, 'nlds': 0.8, 'wc': 0.5, 'ps': 2,
         'game': 0.3}
GAME_N = re.compile(r'\bGame (\d)\b')


def millions(s):
    s = s.strip()
    if ',' in s:
        return int(s.replace(',', '')) / 1e6
    v = float(re.match(r'[\d.]+', s).group(0))
    return v if v < 200 else None


def kind_of(subj, title):
    s = subj
    if re.search(r'Home Run Derby|\bDerby\b', s):
        return 'hrd'
    if re.search(r'All-Star Game|All-Star game|Midsummer Classic', s) and not re.search(r'NBA|NHL|Pro Bowl|WNBA|MLS', s):
        return 'asg'
    if re.search(r'World Series|Fall Classic', s):
        return 'ws'
    if re.search(r'\bALCS\b|American League Championship Series', s):
        return 'alcs'
    if re.search(r'\bNLCS\b|National League Championship Series', s):
        return 'nlcs'
    if re.search(r'\bALDS\b|American League Division Series', s):
        return 'alds'
    if re.search(r'\bNLDS\b|National League Division Series', s):
        return 'nlds'
    if re.search(r'Wild Card', s):
        return 'wc'
    if re.search(r'\b(MLB )?[Pp]ostseason\b|playoffs', s) and not GAME_N.search(s):
        return 'ps'
    return None


def network(sent):
    for n in NETS:
        if re.search(rf'\b{re.escape(n)}\b', sent):
            return {'Fox': 'FOX', 'Apple': 'Apple TV'}.get(n, n)
    return ''


def sentences(text):
    text = re.sub(r'\s+', ' ', text)
    return re.split(r'(?<=[.!?])\s+(?=[A-Z"“(])', text)


ABBR = {'AZ': 'ARI', 'ARI': 'ARI', 'KC': 'KCR', 'SD': 'SDP', 'SF': 'SFG', 'TB': 'TBD', 'WSH': 'WSN', 'WAS': 'WSN',
        'LA': 'LAD', 'LAD': 'LAD', 'LAA': 'ANA', 'ANA': 'ANA', 'CAL': 'ANA', 'MIA': 'FLA', 'FLA': 'FLA', 'MON': 'WSN'}
PAGES = [('ws', 'https://www.sportsmediawatch.com/world-series-ratings-viewership-all-time-chart/',
          'World Series ratings history (all-time chart)'),
         ('lcs', 'https://www.sportsmediawatch.com/mlb-alcs-nlcs-ratings-history/', 'ALCS and NLCS ratings history')]


def tables():
    """Game rows of SMW's World Series (1972-) and LCS (2002-) history pages: (season, kind, game, [away, home], M,
    rating, network, date, page index)."""
    rows = []
    for pg, (name, _, _) in enumerate(PAGES):
        fp = os.path.join(ROOT, 'raw', 'smw', 'pages', name + '.json')
        h = json.load(open(fp, encoding='utf8'))[0]['content']['rendered']
        h = re.sub(r'\s+', ' ', h)
        h = re.sub(r'</t[dh]>', ' | ', h)
        h = re.sub(r'</tr>|</h\d>|</p>', '\n', h)
        t = html.unescape(re.sub(r'<[^>]+>', '', h))
        season = kind = None
        for line in (l.strip() for l in t.split('\n')):
            m = re.match(r'((?:19|20)\d\d)(?::| MLB League Championship)', line)
            if m:
                season = int(m.group(1))
                kind = 'ws' if name == 'ws' else None
                continue
            m = re.match(r'(ALCS|NLCS):', line)
            if m:
                kind = m.group(1).lower()
                continue
            c = [x.strip() for x in line.split('|')]
            if len(c) < 6 or not season or not kind:
                continue
            g = re.match(r'([A-Z]{2,3})-([A-Z]{2,3}) Game (\d)', c[1])
            v = re.match(r'([\d.]+)M', c[5])
            if not g or not v:
                continue
            ids = [ABBR.get(x, x) for x in g.groups()[:2]]
            d = re.search(r'(\d+)/(\d+)', c[0])
            date = f'{season}-{int(d.group(1)):02d}-{int(d.group(2)):02d}' if d else ''
            try:
                rat = float(c[4])
            except ValueError:
                rat = None
            rows.append((season, kind, int(g.group(3)), ids, float(v.group(1)), rat, c[3], date, pg))
    return rows


def main():
    team_ids()
    posts = [json.loads(l) for l in open(os.path.join(ROOT, 'raw', 'smw', 'posts.jsonl'), encoding='utf8')]
    posts.sort(key=lambda p: p['date'])
    cand = defaultdict(list)          # key -> [(viewers, rating, net, post index, sentence)]
    prev = defaultdict(list)          # the same, from "last year (...)" comparisons
    for pi, p in enumerate(posts):
        yr = int(p['date'][:4])
        mon = int(p['date'][5:7])
        season = yr if mon >= 3 else yr - 1
        for sent in sentences(p['text']):
            m = VERB.search(sent)
            if not m or ' | ' in sent:
                continue
            subj, rest = sent[:m.start()], sent[m.end():]
            years = {int(y) for y in re.findall(r'\b(?:19|20)\d\d\b', subj)}
            if years - {season, season + 1}:
                continue
            if OTHER_YEAR.search(re.split(r'[,;:(—–]', subj)[-1]) or re.search(r'(Through|So far|thus far|to date|first (two|three|four|five|six) games|is averaging|are averaging)', subj + ' ' + m.group(0)) or rest.lstrip().startswith('ing'):
                continue
            f = FIG.search(rest)
            if not f or f.start() > 60:
                continue
            # the figure must come before any comparison in the rest of the sentence
            cut = OTHER_YEAR.search(rest)
            if cut and cut.start() < f.start():
                continue
            v = millions(f.group(2))
            if v is None or v < 0.05 or re.search(r'(now|has|have|Including|including|Lacrosse|so far)', subj[-40:] + ' ' + sent[:m.start()]):
                continue
            rat = float(f.group(1)) if f.group(1) else None
            k = kind_of(subj, p['title'])
            gn = GAME_N.search(subj)
            pair = PAIR.search(subj)
            teams = sorted({NICK[pair.group(1)], NICK[pair.group(2)]}) if pair else []
            net = network(subj + ' ' + rest[:f.end() + 40])
            if k in ('asg', 'hrd'):
                if gn or re.search(r'Futures|Celebrity|Selection|Red Carpet|\bDraft\b', subj):
                    continue
                key = (season, k, 0, ())
                # last year's figure, given for comparison, fills a year with no recap of its own
                ly = re.search(r"(?:from|than) last year(?:[^()\d]{0,30}\(|’s audience of |\s)(?:(\d{1,2}\.\d), )?"
                               r"(\d{1,2}(?:\.\d{1,3})?)\s*(?:M|million)", rest)
                if ly:
                    lv = float(ly.group(2))
                    if lv >= FLOOR[k]:
                        prev[(season - 1, k, 0, ())].append((lv, float(ly.group(1)) if ly.group(1) else None, '', pi, sent))
            elif k in ('ws', 'alcs', 'nlcs', 'alds', 'nlds', 'wc'):
                if re.search(r'\bGames\b|primetime games|afternoon games|first two|first three|weekday|weekend', subj):
                    continue
                n = int(gn.group(1)) if gn else 0
                key = (season, k, n, ())
            elif k == 'ps':
                if re.search(r'Games|round|series', subj, re.I):
                    continue
                key = (season, 'ps', 0, ())
            elif teams and len(teams) == 2 and not gn and mon in range(3, 10) and not re.search(
                    r'window|series|Series|regional|coverage|games\b', subj):
                key = (season, 'game', p['date'][:10], tuple(teams))
            else:
                continue
            if v < FLOOR.get(key[1], 0):
                continue
            cand[key].append((v, rat, net, pi, sent))

    for k, c in prev.items():
        if k not in cand:
            cand[k] = c
    # regular-season games: merge posts within 8 days about the same two teams
    merged = defaultdict(list)
    games = sorted((k for k in cand if k[1] == 'game'), key=lambda k: k[2])
    last = {}
    for k in games:
        tk = (k[0], k[3])
        if tk in last and (int(k[2][5:7]) * 31 + int(k[2][8:10])) - last[tk][1] <= 8:
            merged[last[tk][0]] += cand[k]
        else:
            last[tk] = (k, int(k[2][5:7]) * 31 + int(k[2][8:10]))
            merged[k] += cand[k]
    for k in cand:
        if k[1] != 'game':
            merged[k] = cand[k]

    ser = {}
    SER = json.load(open(os.path.join(ROOT, 'series.json'), encoding='utf8'))
    for y, rd, w, l, *_ in SER:
        ser[(y, rd.lower())] = [w, l]
    rs = json.load(open(os.path.join(ROOT, 'ratings.json'), encoding='utf8'))['ws']
    for y, o in rs.items():
        ser.setdefault((int(y), 'ws'), o['teams'])
    out, used = [], {}
    tab = tables()
    have = set()
    np = len(PAGES)
    for season, kind, n, ids, v, rat, net, date, pg in tab:
        out.append([season, kind, n, ids, v, rat, net, date, pg])
        have.add((season, kind, n))
    # series averages from complete tables
    games = defaultdict(list)
    for r in tab:
        games[(r[0], r[1])].append(r)
    for (season, kind), g in games.items():
        tm = ser.get((season, kind))
        if not tm:
            continue
        sz = next((w + l for y, rd, a, b, w, l, *_ in SER if y == season and rd.lower() == kind), None)
        if sz and len({r[2] for r in g}) == sz:
            have.add((season, kind, 0))
            rs_ = [r[5] for r in g if r[5]]
            out.append([season, kind, 0, tm, round(sum(r[4] for r in g) / sz, 3),
                        round(sum(rs_) / sz, 1) if len(rs_) == sz else None, g[0][6], g[0][7], g[0][8]])
    for k, c in merged.items():
        if (k[0], k[1], k[2]) in have:
            continue
        best = None
        for v, *_ in c:
            agree = [x for x in c if abs(x[0] - v) <= 0.03 * v]
            score = (len(agree), max(x[3] for x in agree))
            if best is None or score > best[0]:
                best = (score, v, agree)
        (_, _), v, agree = best
        if len(c) > 1 and best[0][0] * 2 < len(c) and k[1] != 'game':
            if DEBUG:
                print('NO MAJORITY', k, [round(x[0], 2) for x in c])
            continue
        first = min(agree, key=lambda x: x[3])
        rat = next((x[1] for x in agree if x[1] is not None), None)
        net = next((x[2] for x in sorted(agree, key=lambda x: -x[3]) if x[2]), '')
        pi = first[3]
        if pi not in used:
            used[pi] = np + len(used)
        date = posts[first[3]]['date'][:10]
        tms = list(k[3]) or ser.get((k[0], k[1]), [])
        out.append([k[0], k[1], k[2] if isinstance(k[2], int) else 0, tms, round(v, 3), rat, net, date,
                    used[pi]])
        if DEBUG:
            print(k, round(v, 3), rat, net, len(c), '|', first[4][:200])
    # a figure an article gives one game also turns up under another event ("Game 1 window"): keep the table's or
    # the earlier article's
    seen = {}
    for r in sorted(out, key=lambda r: (r[8] >= np, r[7])):
        if r[2]:
            k2 = (r[0], round(r[4], 2))
            if k2 in seen and seen[k2] is not r:
                r.append('drop')
            seen.setdefault(k2, r)
    out = [r for r in out if r[-1] != 'drop']
    arts = [['', t, u] for _, u, t in PAGES] + [None] * len(used)
    for pi, i in used.items():
        p = posts[pi]
        arts[i] = [p['date'][:10], p['title'], p['link']]
    out.sort(key=lambda r: (r[0], r[1], r[2], r[7]))
    json.dump({'e': out, 'a': arts}, open(os.path.join(ROOT, 'smw.json'), 'w', encoding='utf8'),
              ensure_ascii=False, separators=(',', ':'))
    cnt = defaultdict(int)
    for r in out:
        cnt[r[1]] += 1
    print(len(out), 'figures', dict(cnt), len(arts), 'posts', file=sys.stderr)


if __name__ == '__main__':
    main()
