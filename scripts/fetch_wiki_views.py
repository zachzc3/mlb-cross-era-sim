"""Monthly English Wikipedia pageviews of each MLB club's article, a measure of interest for build_fanmap.py.
Wikimedia's pageviews API (CC0 data), human readers only ("user"), one request at a time. A club whose article was
renamed (the Indians, the Oakland Athletics) is summed over its old and new titles.
Usage: python -I fetch_wiki_views.py <wiki_titles.json> <out.json> [first YYYYMM] [last YYYYMM]
Writes {team: {"titles": [...], "m": {YYYYMM: views}}}.
"""
import json, sys, time, urllib.error, urllib.parse, urllib.request

tp, outp = sys.argv[1:3]
a = sys.argv[3] if len(sys.argv) > 3 else '201601'
b = sys.argv[4] if len(sys.argv) > 4 else '202512'
UA = 'baseball-history-site/1.0'
T = json.load(open(tp, encoding='utf8'))
try: out = json.load(open(outp, encoding='utf8'))
except Exception: out = {}
fail = []
for tid, titles in T.items():
    if tid in out: continue
    m = {}
    for title in titles:
        u = ('https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/'
             + urllib.parse.quote(title.replace(' ', '_'), safe='') + f'/monthly/{a}0100/{b}3100')
        for attempt in range(3):                 # on 429, wait as asked (Retry-After) and try again
            try:
                d = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=30))
                for it in d.get('items', []): m[it['timestamp'][:6]] = m.get(it['timestamp'][:6], 0) + it['views']
                break
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 2: time.sleep(int(e.headers.get('Retry-After') or 60)); continue
                fail.append(f'{title}: {e}'); break
            except Exception as e:
                fail.append(f'{title}: {e}'); break
        time.sleep(3)
    out[tid] = {'titles': titles, 'm': m}
    json.dump(out, open(outp, 'w', encoding='utf8'), separators=(',', ':'), sort_keys=True)
print(len(out), 'clubs;', len(fail), 'failed'); print('\n'.join(fail))
