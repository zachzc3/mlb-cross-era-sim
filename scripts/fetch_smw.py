"""Fetch Sports Media Watch's "MLB Ratings" posts through the site's public WordPress API, one request at a time.

python -I scripts/fetch_smw.py

Writes raw/smw/posts.jsonl: {id, date, link, title, text} for every post with the site's mlb-ratings tag (skipping
posts already fetched), and raw/smw/pages/ws.json and lcs.json: its World Series and LCS ratings history charts. The site's figures are published on the TV ratings tab, credited and linked to each article (README).
"""
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'raw', 'smw')
UA = 'sports-history-data-builder/1.0 (personal research script; one request at a time)'
API = 'https://www.sportsmediawatch.com/wp-json/wp/v2/'


def get(path, **q):
    url = API + path + '?' + urllib.parse.urlencode(q)
    for attempt in range(6):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60)
            return json.loads(r.read()), int(r.headers.get('X-WP-TotalPages', '1'))
        except urllib.error.HTTPError as e:
            if e.code == 400:                      # past the last page
                return [], 0
            print('retry', e, file=sys.stderr)
        except Exception as e:
            print('retry', e, file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    raise SystemExit('API kept failing')


def text_of(h):
    h = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', h, flags=re.S)
    h = re.sub(r'</(p|li|h\d|tr)>', '\n', h)
    h = re.sub(r'</t[dh]>', ' | ', h)
    h = re.sub(r'<[^>]+>', ' ', h)
    return re.sub(r'[ \t]+', ' ', html.unescape(h)).strip()


def main():
    os.makedirs(OUT, exist_ok=True)
    op = os.path.join(OUT, 'posts.jsonl')
    have = set()
    if os.path.exists(op):
        have = {json.loads(l)['id'] for l in open(op, encoding='utf8')}
    tags, _ = get('tags', slug='mlb-ratings', _fields='id')
    tag = tags[0]['id']
    n, page = 0, 1
    with open(op, 'a', encoding='utf8') as f:
        while True:
            posts, pages = get('posts', tags=tag, per_page=100, page=page, _fields='id,date,link,title,content')
            for p in posts:
                if p['id'] in have:
                    continue
                f.write(json.dumps({'id': p['id'], 'date': p['date'], 'link': p['link'],
                                    'title': html.unescape(p['title']['rendered']),
                                    'text': text_of(p['content']['rendered'])}, ensure_ascii=False) + '\n')
                n += 1
            print('page', page, 'of', pages, file=sys.stderr)
            if page >= pages or not posts:
                break
            page += 1
            time.sleep(3)
    print('new posts', n, file=sys.stderr)
    pd = os.path.join(OUT, 'pages')
    os.makedirs(pd, exist_ok=True)
    for name, slug in [('ws', 'world-series-ratings-viewership-all-time-chart'), ('lcs', 'mlb-alcs-nlcs-ratings-history')]:
        page, _ = get('pages', slug=slug, _fields='content')
        json.dump(page, open(os.path.join(pd, name + '.json'), 'w', encoding='utf8'))
        time.sleep(3)


if __name__ == '__main__':
    main()
