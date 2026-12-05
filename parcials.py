"""Parcials dels partits del torneig, llegits de l'acta digital (PDF) que Leverade enllaça a cada partit acabat.

L'API pública de Leverade només dona el resultat final; el navegador no pot llegir els PDF (sense CORS), per això
ho fa aquest programa (GitHub Actions, cada 10 min) i desa parcials.json: {id del partit: {acta, a, b, parcials}}.
a/b = resultat de l'Equip A/B de l'acta; parcials = [[A, B], ...] (4 quarts i pròrrogues). La web els gira si cal.
No es desa cap nom de jugador.
"""
import io, json, os, re, sys, urllib.request

import pypdf

API = 'https://api.leverade.com'
TORNEIG = os.environ.get('TORNEIG', '1344716')     # XXI Torneig JJ Coca Vila de Parets, masculí
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'parcials.json')
H = {'Accept': 'application/vnd.api+json', 'User-Agent': 'torneig-parets (parcials)'}


def get(url, accept=True):
    req = urllib.request.Request(url if url.startswith('http') else API + url, headers=H if accept else {'User-Agent': H['User-Agent']})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def num(s):
    s = re.sub(r'\D', '', s or '')
    return int(s) if s else None


def llegeix(pdf):
    """Parcials i final de la primera pàgina de l'acta (casella «1 Periodo … Final»)."""
    t = pypdf.PdfReader(io.BytesIO(pdf)).pages[0].extract_text()
    i = t.find('Periodos extra\n')
    j = t.find('\nFinal\n', i)
    if i < 0 or j < 0:
        return None
    files = [l.split(None, 1) for l in t[i:j].splitlines()[1:]]
    a = [num(f[1]) if len(f) > 1 else None for f in files if f and f[0] == 'A']
    b = [num(f[1]) if len(f) > 1 else None for f in files if f and f[0] == 'B']
    parc = [[x, y] for x, y in zip(a, b) if x is not None and y is not None]
    m = re.search(r'\nFinal\nA ([\d ]+)\nB ([\d ]+)\n', t[j - 1:])
    fa, fb = (num(m.group(1)), num(m.group(2))) if m else (None, None)
    if len(parc) < 4 or fa is None or fb is None:
        return None
    if sum(p[0] for p in parc) != fa or sum(p[1] for p in parc) != fb:
        return None                     # no quadra: millor no posar res
    return {'a': fa, 'b': fb, 'parcials': parc}


def main():
    try:
        vell = json.load(open(OUT))
    except Exception:
        vell = {}
    nou = {}
    grups = json.loads(get(f'/groups?filter=tournament.id:{TORNEIG}&page%5Bsize%5D=50'))['data']
    for g in grups:
        d = json.loads(get(f'/matches?filter=round.group.id:{g["id"]}&page%5Bsize%5D=100'))
        for m in d['data']:
            acta = m['attributes'].get('report')
            if not (m['attributes'].get('finished') and acta):
                continue
            if vell.get(m['id'], {}).get('acta') == acta:
                nou[m['id']] = vell[m['id']]
                continue
            try:
                r = llegeix(get(acta, accept=False))
            except Exception as e:
                print('acta', m['id'], e, file=sys.stderr)
                r = None
            nou[m['id']] = dict(acta=acta, **(r or {}))
            print(m['id'], nou[m['id']])
    if nou != vell:
        with open(OUT, 'w') as f:
            json.dump(nou, f, separators=(',', ':'), sort_keys=True)
        print('parcials.json:', len(nou), 'partits')
    else:
        print('sense canvis')


if __name__ == '__main__':
    main()
