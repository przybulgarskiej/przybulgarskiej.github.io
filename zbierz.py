#!/usr/bin/env python3
"""Zbiera nowości ze źródeł. python3 zbierz.py: tylko pokazuje; --dopisz: dopisuje do dane.tsv.
Źródło, które nie odpowiada albo zmieniło układ, trafia do linii UWAGA, reszta działa dalej."""
import csv, html, json, re, sys, time, urllib.request
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

R = Path(__file__).parent; TZ = ZoneInfo('Europe/Warsaw'); DNI = int(next((a[6:] for a in sys.argv if a.startswith('--dni=')), 6))
UA = 'Mozilla/5.0 (compatible; PrzyBulgarskiej/1.0; +https://przybulgarskiej.github.io/)'
teraz = datetime.now(TZ); od = (teraz - timedelta(days=DNI)).strftime('%Y-%m-%d'); dzis = teraz.strftime('%Y-%m-%d')
with open(R/'dane.tsv', encoding='utf-8', newline='') as f:
    D = list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))
norm = lambda u: (u if 'youtube.com/watch' in u else u.split('?')[0]).split('#')[0].rstrip('/')
znane = {norm(r['url']) for r in D}
if (R/'pominiete.txt').exists(): znane |= {norm(l) for l in (R/'pominiete.txt').read_text(encoding='utf-8').split()}  # odrzucone ręcznie, nie wracają
tytuly = {r['tytul'].lower() for r in D}
czysc = lambda t: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', t))).strip()
SZUM = re.compile(r'gdzie (oglądać|obejrzeć)|typy (na|bukmach)|kursy|^(wystaw|wasze) oceny|^top 10|plebiscyt|informator kibica|^sonda|^tabela |^zobacz wyniki i terminarz|wesołych świąt|życzenia świąteczne|wyniki sondy|twój szybki wybór', re.I)

def pobierz(u):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=40) as r: return r.read().decode('utf-8', 'replace')
        except Exception as x:
            blad = x; time.sleep(4)
    raise blad

def klub(u, z, typ):
    for a, d, t in re.findall(r'<a href="((?:aktualnosci|lech-tv),[^"]+)"\s+class="itemDefault">.*?<ins>([\d |]+)</ins>.*?<span class="Title"><b>(.*?)</b>', pobierz(u), re.S):
        t = czysc(t); yield d.replace(' ', '').replace('|', '-'), '', z, 'wideo' if t.startswith('WIDEO') else typ, t, 'https://www.lechpoznan.pl/' + a.replace('|', '%7C')
def sf():
    for d, a, t in re.findall(r'<span[^>]*>(\d\d\.\d\d\.\d{4})</span></span></span></div>\s*<a href="(/pilka-nozna/[^"]+)" class="teaser__title"[^>]*>(.*?)</a>', pobierz('https://sportowefakty.wp.pl/pilka-nozna/lech-poznan'), re.S):
        yield f'{d[6:]}-{d[3:5]}-{d[:2]}', '', 'sf', 'wideo' if '/wideo/' in a else 'artykul', czysc(t), 'https://sportowefakty.wp.pl' + a
def mz():
    s = pobierz('https://www.meczyki.pl/newsy/lech-poznan/26-t'); juz = set()
    for a, d, reszta in re.findall(r'<a href="(/newsy/[^"]+/\d+)"[^>]*data-news-date-tracker="([^"]+)"[^>]*>(.*?)</a>', s, re.S):
        if a in juz: continue
        juz.add(a); m = re.search(r'class="[^"]*title[^"]*"[^>]*>(.*?)</(?:div|h\d|span|p)>', reszta, re.S) or re.search(r'alt="([^"]+)"', reszta)
        if not m: raise ValueError('brak tytułu')
        t = czysc(m[1]); w = '[WIDEO]' in t; yield d[:10], d[11:16], 'mz', 'wideo' if w else 'artykul', t.replace(' [WIDEO]', ''), 'https://www.meczyki.pl' + a
def rss(u, z, typ):
    for i in ET.fromstring(pobierz(u)).iter('item'):
        d = parsedate_to_datetime(i.findtext('pubDate')).astimezone(TZ); t = re.sub(r'\s*[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]+', '', czysc(i.findtext('title'))).strip()
        yield d.strftime('%Y-%m-%d'), d.strftime('%H:%M'), z, typ, t, i.findtext('link').strip()
LECH = re.compile(r'\blech(a|owi|em|u|ici|itów)?\b|kolejorz', re.I)
def rssl(u, z):
    """RSS całej redakcji: tylko pozycje z Lechem w tytule albo w kategorii."""
    lok = lambda x: x.tag.rsplit('}', 1)[-1]; n = 0
    for i in ET.fromstring(pobierz(u)).iter():
        if lok(i) != 'item': continue
        n += 1; p = {}
        for x in i: p.setdefault(lok(x), []).append((x.text or '').strip())
        t = czysc(p['title'][0]); d = p.get('pubDate') or p['date']
        if not (LECH.search(t) or any(LECH.search(k) for k in p.get('category', []))): continue
        d = (parsedate_to_datetime(d[0]) if p.get('pubDate') else datetime.fromisoformat(d[0])).astimezone(TZ)
        yield d.strftime('%Y-%m-%d'), d.strftime('%H:%M'), z, 'artykul', t, re.sub(r'\?utm_.*', '', p['link'][0])
    if not n: raise ValueError('pusty kanał RSS')
def ps():
    for k in ('pilka-nozna/ekstraklasa.feed', 'pilka-nozna.feed'): yield from rssl('https://przegladsportowy.onet.pl/' + k, 'ps')
def rg():
    for k in ('tag/lech-poznan/feed/', 'feed/'): yield from rssl('https://radiogol.pl/' + k, 'rg')
def tvp():
    for t, a, d in re.findall(r'"type": "(?:news|video)",\s*"title" : "((?:[^"\\]|\\.)*)",\s*"url" : "([^"]*)".*?"release_date_tz"\s*:\s*"([^"]+)"', pobierz('https://sport.tvp.pl/tag?tag=lech%20poznan'), re.S):
        d = datetime.fromisoformat(d).astimezone(TZ); t = czysc(json.loads(f'"{t}"')); w = bool(re.search(r'\[?\(?wideo\)?\]?$', t, re.I))
        yield d.strftime('%Y-%m-%d'), d.strftime('%H:%M'), 'tvp', 'wideo' if w else 'artykul', t, 'https://sport.tvp.pl' + a.replace('\\/', '/')
def yt(kanal, z, typ, tylko=''):
    for w in re.findall(r'<entry>.*?</entry>', pobierz('https://www.youtube.com/feeds/videos.xml?channel_id=' + kanal), re.S):
        t = czysc(html.unescape(re.search(r'<title>(.*?)</title>', w, re.S)[1])); d = datetime.fromisoformat(re.search(r'<published>(.*?)<', w)[1]).astimezone(TZ)
        if '/shorts/' in w or not re.search(tylko, t, re.I): continue
        yield d.strftime('%Y-%m-%d'), d.strftime('%H:%M'), z, 'podcast' if 'PODCAST' in t else typ, t, 'https://www.youtube.com/watch?v=' + re.search(r'<yt:videoId>(.*?)<', w)[1]
def kks():
    for p in json.loads(pobierz('https://kkslech.com/wp-json/wp/v2/posts?per_page=40&_fields=date,title,link')):
        t = czysc(p['title']['rendered']); yield p['date'][:10], p['date'][11:16], 'kks', 'wideo' if re.match(r'(Gole|Bramki) i skrót', t) else 'artykul', t, p['link']
def epo():
    nr = max([int(m[1]) for u in znane if (m := re.search(r'news-news-(\d+)', u))] or [0])
    w = re.findall(r'<a href="(/news-news-(\d+)-[^"]+)" class="masonryPosts.*?itemTitle">(.*?)</h4>', pobierz('https://epoznan.pl/sport'), re.S)
    if not w: raise ValueError('nic nie odczytano, układ strony mógł się zmienić')
    for a, n, t in w:
        if int(n) > nr and re.search(r'lech(a|owi|em|u|ici)?\b|kolejorz|stadionie w poznaniu|bułgarsk', czysc(t), re.I): yield dzis, '', 'epo', 'artykul', czysc(t), 'https://epoznan.pl' + a

ZR = {'lechpoznan.pl': lambda: klub('https://www.lechpoznan.pl/aktualnosci,2.html', 'lech', 'klub'), 'lechpoznan.pl str. 2': lambda: klub('https://www.lechpoznan.pl/aktualnosci,2.html?page=2', 'lech', 'klub'),
      'Lech TV': lambda: yt('UCEkMD0JOR9mFWp3n_H6olAQ', 'lechtv', 'wideo'), 'SportoweFakty': sf, 'Meczyki': mz, 'Weszło': lambda: rss('https://weszlo.com/tag/lech-poznan/feed/', 'wsz', 'artykul'),
      'KKSLECH.com': kks, 'Poznański Express': lambda: rss('https://anchor.fm/s/db24df0c/podcast/rss', 'pe', 'podcast'), 'ePoznań': epo,
      'Przegląd Sportowy': ps, 'TVP Sport': tvp, 'Głos Wielkopolski': lambda: rssl('https://gloswielkopolski.pl/rss/gloswielkopolski_sport.xml', 'gw'), 'Kibic Poznański': lambda: rssl('https://kibicpoznanski.pl/feed/', 'kp'),
      'RadioGOL': rg, 'Sportowe Pyry': lambda: yt('UCyDMUJ-PDI9nJtV4HD37f6w', 'pyry', 'podcast', '^sportowe pyry')}
nowe = []; stan = {}
for n, f in ZR.items():
    try: l = list(f())
    except Exception as x: print(f'UWAGA {n}: {type(x).__name__} {x}'); continue
    stan[n] = len(l)
    if not l and n not in ('ePoznań', 'Przegląd Sportowy', 'Głos Wielkopolski'):  # tu brak Lecha jest możliwy
        print(f'UWAGA {n}: nic nie odczytano, układ strony mógł się zmienić')
    for r in l:
        r = [re.sub(r'[\t\r\n]', ' ', x) for x in r]
        if r[0] < od or norm(r[5]) in znane or not r[4] or SZUM.search(r[4]) or '/bukmacherzy/' in r[5]: continue
        if r[2] in ('lech', 'lechtv') and r[4].lower() in tytuly: continue
        znane.add(norm(r[5])); tytuly.add(r[4].lower()); nowe.append(r)
nowe.sort(key=lambda r: (r[0], r[1]), reverse=True)
print('odczytano:', stan); print(f'NOWE: {len(nowe)}')
for r in nowe: print(' | '.join(r))
if nowe and '--dopisz' in sys.argv:
    s = (R/'dane.tsv').read_text(encoding='utf-8').splitlines()
    (R/'dane.tsv').write_text('\n'.join([s[0]] + ['\t'.join(r) for r in nowe] + s[1:]) + '\n', encoding='utf-8'); print('dopisano')
if '--dopisz' in sys.argv:
    c = json.loads((R/'config.json').read_text(encoding='utf-8')); c['aktualizacja'] = teraz.strftime('%Y-%m-%d %H:%M')
    (R/'config.json').write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding='utf-8')
