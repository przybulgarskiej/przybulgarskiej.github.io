#!/usr/bin/env python3
"""Buduje stronę z dane.tsv, plotki.json i config.json do katalogu public/.
Uruchom: python3 build.py   (obrazki podglądu wymagają biblioteki Pillow)"""
import csv, hashlib, html, json, os, re, shutil, sys
from datetime import datetime, date
from email.utils import format_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

R = Path(__file__).parent; OUT = R / 'public'; TZ = ZoneInfo('Europe/Warsaw')
C = json.loads((R/'config.json').read_text(encoding='utf-8'))
PL = json.loads((R/'plotki.json').read_text(encoding='utf-8'))
BAZA = C['adres'].rstrip('/') + '/'
MIES = 'sty lut mar kwi maj cze lip sie wrz paź lis gru'.split()
TYPY = {'klub': 'komunikat', 'artykul': 'artykuł', 'wideo': 'wideo', 'podcast': 'podcast'}
e = lambda x: html.escape(str(x), quote=True)
pid = lambda url: hashlib.sha1(url.encode()).hexdigest()[:10]

with open(R/'dane.tsv', encoding='utf-8', newline='') as f:
    D = list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))
urls = set()
for n, r in enumerate(D, 2):
    if None in r.values() or None in r: sys.exit(f'dane.tsv, wiersz {n}: zła liczba kolumn')
    if r['zrodlo'] not in C['zrodla']: sys.exit(f'dane.tsv, wiersz {n}: nieznane źródło {r["zrodlo"]}')
    if r['typ'] not in TYPY: sys.exit(f'dane.tsv, wiersz {n}: nieznany typ {r["typ"]}')
    if not r['url'].startswith('https://'): sys.exit(f'dane.tsv, wiersz {n}: zły adres')
    if r['url'] in urls: sys.exit(f'dane.tsv, wiersz {n}: powtórzony adres')
    urls.add(r['url'])
    r['dt'] = datetime.strptime(r['data'] + ' ' + (r['godzina'] or '00:00'), '%Y-%m-%d %H:%M').replace(tzinfo=TZ)
    r['pid'] = pid(r['url']); r['z'] = C['zrodla'][r['zrodlo']]
    d = r['dt']; r['kiedy'] = f'{d.day} {MIES[d.month-1]}' + (f', {r["godzina"]}' if r['godzina'] else '')
    r['t'] = ' '.join(k for k, _, w in C['tematy'] if re.search(w, r['tytul'], re.I))
D.sort(key=lambda r: r['dt'], reverse=True)  # sortowanie stabilne: przy tej samej dacie kolejność z pliku
PO = {r['url']: r for r in D}
# Ten sam news w kilku redakcjach: jedna pozycja na liście i „Piszą też” (grupy.json). V = pozycje widoczne na listach.
schowane = set()
for g in json.loads((R/'grupy.json').read_text(encoding='utf-8')):
    for u in [g['glowny'], *g['tez']]:
        if u not in PO: sys.exit(f'grupy.json: adresu nie ma w dane.tsv: {u}')
        if u in schowane or PO[u].get('tez'): sys.exit(f'grupy.json: adres w dwóch grupach: {u}')
        if (PO[u]['typ'] == 'artykul') != (PO[g['glowny']]['typ'] == 'artykul'): sys.exit(f'grupy.json: różne kolumny: {u}')
    G = PO[g['glowny']]; G['tez'] = sorted((PO[u] for u in g['tez']), key=lambda q: q['dt'], reverse=True); schowane |= set(g['tez'])
    G['t'] = ' '.join(dict.fromkeys(' '.join([G['t'], *(q['t'] for q in G['tez'])]).split()))
V = [r for r in D if r['url'] not in schowane]
def pisza_tez(r):
    ile = {r['z']: 1}; l = []
    for q in r.get('tez', []):
        ile[q['z']] = n = ile.get(q['z'], 0) + 1
        l.append(f'<a href="{e(q["url"])}" title="{e(q["tytul"])}">{e(q["z"])}{f" ({n})" if n > 1 else ""}</a>')
    return f'<span class="m pt">Piszą też: {", ".join(l)}</span>' if l else ''
akt = datetime.strptime(C['aktualizacja'], '%Y-%m-%d %H:%M').replace(tzinfo=TZ)
dzis = date.fromisoformat(os.environ['DZIS']) if os.environ.get('DZIS') else datetime.now(TZ).date()  # DZIS=RRRR-MM-DD: podgląd innego dnia

# Statystyki: GoatCounter, bez plików cookie. Pusty kod w config.json = brak statystyk.
KOD = C.get('goatcounter', '')
STAT = f'''<script>document.querySelectorAll('a[href^="http"]').forEach(function(a){{if(a.host!==location.host)a.setAttribute('data-goatcounter-click','wyjscie/'+a.host.replace(/^www[.]/,''))}})</script>
<script data-goatcounter="https://{e(KOD)}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
''' if KOD else ''

# Skrót treści w adresie: po zmianie wyglądu przeglądarka nie użyje starego pliku z pamięci.
def wersja(plik): return hashlib.sha1((Path('static') / plik).read_bytes()).hexdigest()[:8]
# Linki do źródeł, RSS i profili otwierają się w nowej karcie; menu serwisu zostaje w tej samej.
def nowe_karty(h):
    return re.sub(r'<a (?=[^>]*href="(?:https?://|[^"]*feed[^"]*[.]xml"))(?![^>]*target=)', '<a target="_blank" rel="noopener" ', h)

def strona(tytul, opis, tresc, g='', sciezka='', obraz='static/og.jpg', index=True, js=False):
    rob = '' if index else '<meta name="robots" content="noindex,follow">\n'
    soc = ''.join(f'<a href="{e(C[k])}">{n}</a>' for k, n in (('x', 'X'), ('facebook', 'Facebook')) if C[k])
    kon = f' Kontakt: <a href="mailto:{e(C["kontakt"])}">{e(C["kontakt"])}</a>.' if C['kontakt'] else ''
    return nowe_karty(f'''<!DOCTYPE html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(tytul)}</title>
<meta name="description" content="{e(opis)}">
{rob}<link rel="canonical" href="{BAZA}{sciezka}">
<link rel="alternate" type="application/rss+xml" title="{e(C['nazwa'])}: wszystko" href="{BAZA}feed.xml">
<link rel="alternate" type="application/rss+xml" title="{e(C['nazwa'])}: plotki transferowe" href="{BAZA}feed-plotki.xml">
<meta property="og:type" content="website"><meta property="og:site_name" content="{e(C['nazwa'])}"><meta property="og:locale" content="pl_PL">
<meta property="og:title" content="{e(tytul)}"><meta property="og:description" content="{e(opis)}">
<meta property="og:url" content="{BAZA}{sciezka}"><meta property="og:image" content="{BAZA}{obraz}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{g}favicon.ico?v={wersja("favicon.ico")}" sizes="16x16 32x32 48x48">
<link rel="icon" type="image/png" sizes="192x192" href="{g}static/ikona.png?v={wersja("ikona.png")}">
<link rel="apple-touch-icon" href="{g}static/apple-touch-icon.png?v={wersja("apple-touch-icon.png")}">
<link rel="manifest" href="{g}manifest.webmanifest"><meta name="theme-color" content="#0b47a8">
<link rel="stylesheet" href="{g}static/styl.css?v={wersja("styl.css")}">
</head>
<body>
<header class="gora"><div class="w"><a class="logo" href="{g or './'}"><img src="{g}static/ikona.svg" width="40" height="40" alt="">{e(C['nazwa'])}</a>
<nav><a href="{g}#media">Media</a><a href="{g}#wideo">Wideo i podcasty</a><a href="{g}#klub">Klub</a><a href="{g}plotki/">Plotki</a><a href="{g}feed.xml">RSS</a></nav></div></header>
{tresc}
<footer class="stopka"><div class="w"><p>Niezależny serwis kibicowski, niezwiązany z KKS Lech Poznań S.A. ani z wydawcami. Pokazujemy tytuły i linki, pełne teksty zostają u autorów.{kon}</p>
<div><a href="{g}feed.xml">RSS: wszystko</a><a href="{g}feed-plotki.xml">RSS: plotki</a><a href="{g}prywatnosc/">Prywatność</a>{soc}</div></div></footer>
{f'<script src="{g}static/filtry.js?v={wersja("filtry.js")}"></script>' if js else ''}
{STAT}</body>
</html>
''')

ZN = {'klub': 'Klub: zostaje', 'media': 'Piszą media', 'slaba': 'Mało pewne', 'tak': 'Sprawdziło się', 'nie': 'Nie potwierdziło się'}
def plotka(p):
    k = p['wynik'] or p['moc']
    return f'''<article class="pl{' nie-w' if p['wynik']=='nie' else ''}" data-w="{p['wynik'] or 'tok'}"><div class="r"><a class="c" href="{e(p['url'])}">{e(p['kto'])}</a><span class="znak {k}">{ZN[k]}</span></div>
<div class="s">{e(p['skad'])}</div><div class="o">{e(p['opis'])}</div><div class="m">{e(p['zrodla'])}</div></article>'''
def grupy():
    s = ''
    for k, n in (('przyjdzie', 'Kto przyjdzie?'), ('odejdzie', 'Kto odejdzie?')):
        l = sorted((p for p in PL['plotki'] if p['grupa'] == k), key=lambda p: bool(p['wynik']))
        s += f'<div><h3>{n}</h3>' + ''.join(map(plotka, l)) + '</div>'
    return f'<div class="dwa">{s}</div>'
def sekcja_plotek(h):
    il = lambda f: sum(1 for p in PL['plotki'] if f(p))
    fl = ''
    if any(p['wynik'] for p in PL['plotki']):  # filtry mają sens dopiero, gdy coś się rozstrzygnie
        st = [('all', 'Wszystkie', il(lambda p: 1)), ('tok', 'W toku', il(lambda p: not p['wynik'])), ('tak', 'Sprawdziło się', il(lambda p: p['wynik'] == 'tak')), ('nie', 'Nie potwierdziło się', il(lambda p: p['wynik'] == 'nie'))]
        fl = '<div class="f" hidden>' + ''.join(f'<button data-s="{a}" aria-pressed="{"true" if a=="all" else "false"}">{b} · {c}</button>' for a, b, c in st) + '</div>'
    rank = {}
    for p in PL['plotki']:
        if p['wynik']: a = rank.setdefault(p['autor'], [0, 0]); a[1] += 1; a[0] += p['wynik'] == 'tak'
    rk = ''
    if rank: rk = '<div><h3 class="c" style="font-size:26px">Kto miał rację</h3><p>' + ' · '.join(f'<b>{e(a)}</b> {x} z {y}' for a, (x, y) in sorted(rank.items(), key=lambda i: -i[1][0])) + '</p></div>'
    return f'<section class="plotki" id="plotki"><div class="w"><div class="gl"><{h}>Plotki transferowe</{h}></div>{fl}{grupy()}{rk}</div></section>'

def poz(r): return f'<li data-t="{r["t"]}"{" data-kks" if r["zrodlo"] == "kks" else ""}><a href="{e(r["url"])}"><b>{e(r["tytul"])}</b><span class="m">{e(r["z"])} · {r["kiedy"]}</span></a>{pisza_tez(r)}</li>'
GRA = '<svg width="22" height="22" viewBox="0 0 24 24" role="img" aria-label="Wideo"><path d="M8 5l12 7-12 7z" fill="#fff"/></svg>'
MIK = '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0b1630" stroke-width="2" role="img" aria-label="Podcast"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0014 0M12 18v3"/></svg>'
def pozw(r):
    p = r['typ'] == 'podcast'
    return f'<li data-t="{r["t"]}"><a href="{e(r["url"])}"><span class="ik{" p" if p else ""}">{MIK if p else GRA}</span><span><b>{e(r["tytul"])}</b><span class="m">{e(r["z"])} · {r["kiedy"]}</span></span></a>{pisza_tez(r)}</li>'
def kolumna(id, n, l, f, extra='', kl=''): return f'<section class="k{kl}" id="{id}"><h2>{n} <span>{len(l)}</span></h2>{extra}<ul>{"".join(map(f, l))}</ul><button class="wiecej" hidden></button></section>'

m, t = C['mecz'], C['temat']; T = PO[t['url']]; tez = [PO[u] for u in t['tez']]
temat = f'''<article class="temat"><span class="c n">Temat dnia</span><h1><a href="{e(T['url'])}">{e(T['tytul'])}</a></h1><div class="m"><b>{e(T['z'])}</b> · {T['kiedy']}</div><p>{e(t['opis'])}</p>
{'<div class="tez"><span class="m"><b>Piszą też</b></span>' + ''.join(f'<a href="{e(x["url"])}"><b>{e(x["z"])}</b><span>{e(x["tytul"])}</span></a>' for x in tez) + '</div>' if tez else ''}</article>'''
# Mniejsze tematy: najwyżej dwa, nie starsze niż 3 dni.
def mini(x):
    P = PO[x['url']]; inne = {}
    for q in sorted((PO[u] for u in x.get('tez', [])), key=lambda q: q['dt'], reverse=True):  # z każdego źródła najnowszy tekst
        if q['z'] != P['z']: inne.setdefault(q['z'], q)
    tez_ = '<span class="m tu">Piszą też: ' + ', '.join(f'<a href="{e(q["url"])}" title="{e(q["tytul"])}">{e(z)}</a>' for z, q in inne.items()) + '</span>' if inne else ''
    return f'<article class="mini"><h2><a href="{e(P["url"])}">{e(P["tytul"])}</a></h2><span class="m"><b>{e(P["z"])}</b> · {P["kiedy"]}</span>{tez_}</article>'
obok = [x for x in C.get('tematy_obok', []) if x['url'] != t['url'] and (dzis - PO[x['url']]['dt'].date()).days <= 3][:2]
nast = [x for x in C['terminarz'] if date.fromisoformat(x[0]) >= dzis]
# „Kup bilet” przy najbliższym meczu u siebie: adres meczu z config.json (bilety: {data: url}), a bez niego strona biletowa klubu.
dom = next((x[0] for x in nast if x[2].endswith('u siebie')), '')
def bilet(d): return f' <a class="bilet" href="{e(C.get("bilety", {}).get(d, "https://bilety.lechpoznan.pl/"))}">Kup bilet</a>' if d == dom else ''
term = ''.join(f'<li><b>{e(k)}</b><span>{e(x)}{bilet(d)}</span></li>' for d, k, x in nast[:4])
po_meczu = (dzis - date.fromisoformat(m['data'])).days
# Co prowadzi na górze: wynik (do 2 dni po meczu), mecz (w dniu meczu) albo tematy z mediów (wszystkie inne dni).
widok = 'wynik' if po_meczu == 0 else 'mecz' if nast and nast[0][0] == dzis.isoformat() else 'wynik' if 0 < po_meczu <= 2 else 'tematy'
if widok == 'wynik':
    hero = f'''<section class="hero"><div class="w"><div class="mecz"><small>Ostatni mecz · {e(m['opis'])}</small><div><div class="c{'' if 'Lech' in m['gosp'] else ' r'}"><span>{e(m['gosp'])}</span><span>{m['g1']}</span></div><div class="c{'' if 'Lech' in m['gosc'] else ' r'}"><span>{e(m['gosc'])}</span><span>{m['g2']}</span></div></div><ul><li><small>{e(m['komentarz'])}</small></li>{term}</ul></div>
{temat}</div></section>'''
elif widok == 'mecz':
    ryw, gdzie = nast[0][2].rsplit(', ', 1); L = '<div class="c"><span>Lech Poznań</span></div>'; X = f'<div class="c r"><span>{e(ryw)}</span></div>'
    hero = f'''<section class="hero"><div class="w"><div class="mecz"><small>Dziś mecz, {e(gdzie)}{bilet(nast[0][0])}</small><div>{L + X if gdzie == 'u siebie' else X + L}</div><div class="c godz"><span>{e(nast[0][1].split(', ')[1])}</span></div><ul><li><small>Kolejne mecze:</small></li>{''.join(f'<li><b>{e(k)}</b><span>{e(x)}</span></li>' for d, k, x in nast[1:4])}</ul></div>
{temat}</div></section>'''
else:
    ile = (date.fromisoformat(nast[0][0]) - dzis).days if nast else 0
    belka = (f'<b class="c">{"Jutro mecz" if ile == 1 else f"{ile} dni do meczu"}</b>' + ''.join(f'<span><b>{e(k)}</b> {e(x)}{bilet(d)}</span>' for d, k, x in nast[:2])) if nast else ''
    hero = f'''<section class="hero hB"><div class="w{'' if obok else ' sam'}">{temat}{'<div class="obok">' + ''.join(map(mini, obok)) + '</div>' if obok else ''}
<div class="belka">{belka}<small>Ostatnio: {e(m['gosp'])} {m['g1']}:{m['g2']} {e(m['gosc'])}, {e(m['opis'].split(' · ')[-1])}</small></div></div></section>'''
print('Góra strony:', widok, '| mniejsze tematy:', len(obok))
filt = '<div class="w" style="padding-top:28px"><div class="f" hidden><button data-f="all" aria-pressed="true">Wszystko · %d</button>%s</div></div>' % (len(V), ''.join(f'<button data-f="{k}" aria-pressed="false">{e(n)} · {sum(k in r["t"].split() for r in V)}</button>' for k, n, _ in C['tematy']))
kol = '<main class="w kol">' + kolumna('media', 'W mediach', [r for r in V if r['typ'] == 'artykul'], poz) + kolumna('wideo', 'Wideo i podcasty', [r for r in V if r['typ'] in ('wideo', 'podcast')], pozw, '<img src="static/stadion.jpg" alt="" width="960" height="540">', ' d') + kolumna('klub', 'Z klubu', [r for r in V if r['typ'] == 'klub'], poz) + '</main>'
def skrot(k, n):
    l = sorted((p for p in PL['plotki'] if p['grupa'] == k and not p['wynik']), key=lambda p: p['data'], reverse=True)[:3]
    return f'<div><h3>{n}</h3><ul>' + ''.join(f'<li><a href="{e(p["url"])}"><b>{e(p["kto"])}</b><span class="m">{e(p["skad"])}</span></a><span class="znak {p["moc"]}">{ZN[p["moc"]]}</span></li>' for p in l) + '</ul></div>'
pasek = f'<div class="w"><section class="pasek" id="plotki"><div class="gl"><h2>Plotki transferowe</h2><a href="plotki/">Wszystkie plotki ({len(PL["plotki"])})</a></div><div class="dwa">{skrot("przyjdzie", "Kto przyjdzie?")}{skrot("odejdzie", "Kto odejdzie?")}</div></section></div>'

# Rozmowy: trzy najnowsze z rozmowy.json, filmy z YouTube w oficjalnym odtwarzaczu z miniaturą kanału. Inne źródło (np. TVP, które blokuje osadzanie): własny kafelek z linkiem.
def odtwarzacz(u):
    if m := re.search(r'(?:youtube[.]com/watch[?]v=|youtu[.]be/)([\w-]{11})', u): return f'https://www.youtube-nocookie.com/embed/{m[1]}'
def rozmowa(x):
    d = date.fromisoformat(x['data']); o = odtwarzacz(x['url']); kto = f'rozmawia {x["prowadzi"]}' if x.get('prowadzi') else x['cykl']
    ekran = f'<iframe src="{e(o)}" title="{e(x["gosc"])}, {e(kto)}" loading="lazy" allow="fullscreen; encrypted-media; picture-in-picture" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe>' if o else f'<a class="ekran" href="{e(x["url"])}"><span class="gr">{GRA}</span><span class="c kto">{e(x.get("haslo") or x["gosc"])}</span><span class="gdzie">Obejrzyj w {e(x["zrodlo"])}</span></a>'
    return f'''<article class="rz">{ekran}<h3><a href="{e(x['url'])}">{e(x['gosc'])}</a></h3><span class="pr">{e(kto)}</span><p>{e(x['opis'])}</p><span class="m">{e(x['zrodlo'])} · {d.day} {MIES[d.month-1]}{f' {d.year}' if d.year != dzis.year else ''} · {e(x['czas'])}</span></article>'''
RZ = sorted(json.loads((R/'rozmowy.json').read_text(encoding='utf-8')), key=lambda x: x['data'], reverse=True)[:3]
rozmowy = f'<div class="w"><section id="rozmowy"><h2 class="rh">Rozmowy o Lechu</h2><div class="rzs">{"".join(map(rozmowa, RZ))}</div></section></div>' if RZ else ''

def rss(tyt, opis, plik, wpisy):
    x = ''.join(f'<item><title>{e(a)}</title><link>{e(l)}</link><guid isPermaLink="false">{g}</guid><pubDate>{format_datetime(d)}</pubDate><description>{e(o)}</description></item>\n' for a, l, g, d, o in wpisy)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>{e(tyt)}</title><link>{BAZA}</link><description>{e(opis)}</description><language>pl</language><lastBuildDate>{format_datetime(akt)}</lastBuildDate><image><url>{BAZA}static/ikona.png</url><title>{e(tyt)}</title><link>{BAZA}</link></image><atom:link href="{BAZA}{plik}" rel="self" type="application/rss+xml"/>\n{x}</channel></rss>\n'

def obrazki():
    try: from PIL import Image, ImageDraw, ImageFont, ImageOps
    except ImportError: print('brak Pillow: bez obrazków podglądu'); return False
    tlo = ImageOps.fit(Image.open(R/'static/stadion.jpg').convert('RGB'), (1200, 630)); tlo = Image.blend(tlo, Image.new('RGB', tlo.size, '#0a2f78'), .62)
    F = lambda n: ImageFont.truetype(str(R/'fonts/BarlowCondensed-Bold.ttf'), n)
    def rys(tekst, dol, plik):
        im = tlo.copy(); d = ImageDraw.Draw(im)
        for n in range(92, 47, -4):
            f = F(n); w, l = [], ''
            for s in tekst.split(' '):
                if l and d.textlength(l + ' ' + s, font=f) > 1070: w.append(l); l = s
                else: l = (l + ' ' + s).strip()
            w.append(l)
            if len(w) * n * 1.08 <= 370: break
        y = 70
        for l in w: d.text((64, y), l, font=f, fill='white'); y += n * 1.08
        d.rounded_rectangle((64, 520, 124, 580), 10, fill='white'); d.text((94, 550), 'PB', font=F(34), fill='#0b47a8', anchor='mm')
        d.text((144, 550), C['nazwa'], font=F(40), fill='white', anchor='lm'); d.text((1136, 550), dol, font=F(32), fill='#dce8ff', anchor='rm')
        im.save(plik, quality=84)
    rys('Wszystko, co piszą i\u00a0mówią\u00a0o\u00a0Lechu', 'media · wideo · podcasty', OUT/'static/og.jpg')
    rys('Plotki transferowe: kto przyjdzie, kto odejdzie', PL['okno'], OUT/'static/og-plotki.jpg')
    for r in D: rys(r['tytul'], r['z'], OUT/f'm/{r["pid"]}/og.jpg')
    return True

shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir()
shutil.copytree(R/'static', OUT/'static'); shutil.copytree(R/'fonts', OUT/'fonts', ignore=shutil.ignore_patterns('*.ttf'))
W = lambda p, s: ((OUT/p).parent.mkdir(parents=True, exist_ok=True), (OUT/p).write_text(s, encoding='utf-8'))
W('index.html', strona(f'{C["nazwa"]}: wszystko o Lechu Poznań', C['opis'], hero + filt + kol + pasek + rozmowy, js=True))
W('plotki/index.html', strona(f'Plotki transferowe Lecha Poznań, {PL["okno"]}', 'Kto może przyjść do Lecha, kto odejść i kto o tym pisze.', sekcja_plotek('h1'), '../', 'plotki/', 'static/og-plotki.jpg', js=True))
for r in D:
    inne = ''.join(poz(x) for x in [x for x in V if x is not r][:6])
    czas = 'Obejrzyj' if r['typ'] == 'wideo' else 'Posłuchaj' if r['typ'] == 'podcast' else 'Czytaj'
    W(f'm/{r["pid"]}/index.html', strona(r['tytul'], f'{r["z"]}, {r["kiedy"]}. Więcej o Lechu na {C["nazwa"]}.', f'<section class="jeden"><div class="w"><div class="m">{e(r["z"])} · {TYPY[r["typ"]]} · {r["kiedy"]}</div><h1>{e(r["tytul"])}</h1><a class="btn" href="{e(r["url"])}">{czas} u źródła: {e(r["z"])}</a></div></section><div class="w dalej"><h2>Najnowsze o Lechu</h2><div class="k"><ul>{inne}</ul></div><a href="../../" style="font-weight:700;color:var(--blue)">Zobacz wszystko</a></div>', '../../', f'm/{r["pid"]}/', f'm/{r["pid"]}/og.jpg', index=False))
W('prywatnosc/index.html', strona('Prywatność', 'Co się dzieje z danymi osób, które odwiedzają stronę.', '''<section class="jeden"><div class="w"><h1>Prywatność</h1><div class="pryw">
<p><b>Sami nie zapisujemy na Twoim urządzeniu plików cookie i nie prosimy o żadne dane.</b> Nie ma tu kont, formularzy ani reklam.</p>
<p><b>Statystyki.</b> Odwiedziny liczy GoatCounter, bez plików cookie. Widzimy, które strony są otwierane, skąd przychodzą czytelnicy, z jakiego kraju, przeglądarki i rodzaju urządzenia korzystają oraz w które źródła klikają. Nie wiemy, kim jesteś.</p>
<p><b>Filmy.</b> Rozmowy na stronie głównej wyświetla odtwarzacz YouTube (Google). Gdy się wczytuje, Twoja przeglądarka łączy się z YouTube, a po włączeniu filmu YouTube może zapisać na urządzeniu własne pliki.</p>
<p><b>Serwer.</b> Strona działa na GitHub Pages. GitHub może ze względów bezpieczeństwa zapisywać adresy IP odwiedzających.</p>
<p><b>Linki.</b> Po przejściu do źródła obowiązują zasady tamtej strony.</p></div></div></section>''', '../', 'prywatnosc/', index=False))
W('404.html', strona('Nie ma takiej strony', 'Wróć na stronę główną.', f'<section class="jeden"><div class="w"><h1>Nie ma takiej strony</h1><a class="btn" href="{BAZA}">Strona główna</a></div></section>', BAZA, '404.html', index=False))
W('feed.xml', rss(C['nazwa'], C['opis'], 'feed.xml', [(r['tytul'], f'{BAZA}m/{r["pid"]}/', r['pid'], r['dt'], f'{r["z"]} · {TYPY[r["typ"]]}' + (f'. Piszą też: {", ".join(dict.fromkeys(q["z"] for q in r["tez"]))}' if r.get('tez') else '')) for r in V[:60]]))
W('feed-plotki.xml', rss(C['nazwa'] + ': plotki transferowe', 'Plotki o Lechu z oceną źródła.', 'feed-plotki.xml', [(f'{p["kto"]}: {ZN[p["wynik"] or p["moc"]].lower()}', BAZA + 'plotki/', pid(p['url'] + p['wynik']), datetime.fromisoformat(p['rozliczono'] or p['data']).replace(tzinfo=TZ), f'{p["opis"]} Źródło: {p["zrodla"]}') for p in sorted(PL['plotki'], key=lambda p: p['rozliczono'] or p['data'], reverse=True)]))
W('dane.json', json.dumps([{k: r[k] for k in ('pid', 'data', 'godzina', 'z', 'typ', 'tytul', 'url')} for r in D], ensure_ascii=False))
W('robots.txt', f'User-agent: *\nAllow: /\nSitemap: {BAZA}sitemap.xml\n')
W('sitemap.xml', f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>{BAZA}</loc></url><url><loc>{BAZA}plotki/</loc></url></urlset>\n')
shutil.copy(R/'static/favicon.ico', OUT/'favicon.ico')
W('manifest.webmanifest', json.dumps({'name': C['nazwa'], 'short_name': C['nazwa'], 'lang': 'pl', 'start_url': './', 'display': 'browser', 'background_color': '#ffffff', 'theme_color': '#0b47a8', 'icons': [{'src': 'static/ikona.png', 'sizes': '192x192', 'type': 'image/png'}, {'src': 'static/ikona-512.png', 'sizes': '512x512', 'type': 'image/png'}]}, ensure_ascii=False))
W('.nojekyll', '')
o = obrazki()
print(f'OK: {len(D)} pozycji, obrazki: {o}')
