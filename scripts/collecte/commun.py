"""Outils partagés des collecteurs : téléchargement poli avec cache disque, nettoyage HTML, géocodage BAN."""
import hashlib
import html
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
CACHE = RACINE / 'data' / 'cache'
UA = 'Mozilla/5.0 (carte-aop-fromages; collecte respectueuse)'
AUJOURDHUI = date.today().isoformat()
_dernier = {}
# Python.org sur macOS n'a pas de magasin de certificats : on prend celui du système.
SSL = ssl.create_default_context(cafile='/etc/ssl/cert.pem' if Path('/etc/ssl/cert.pem').exists() else None)


def telecharger(url, delai=1.0, cache=True):
    """GET avec cache (data/cache) et un délai minimal par domaine."""
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / (hashlib.sha1(url.encode()).hexdigest() + '.html')
    if cache and f.exists():
        return f.read_text(encoding='utf-8', errors='replace')
    hote = urllib.parse.urlsplit(url).netloc
    attente = _dernier.get(hote, 0) + delai - time.time()
    if attente > 0:
        time.sleep(attente)
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept-Language': 'fr'})
    with urllib.request.urlopen(req, timeout=30, context=SSL) as r:
        texte = r.read().decode('utf-8', errors='replace')
    _dernier[hote] = time.time()
    f.write_text(texte, encoding='utf-8')
    return texte


def pdf_texte(url, delai=2.0, layout=True):
    """PDF publié par une source → texte (pdftotext -layout), PDF gardé en cache dans data/cache."""
    import subprocess
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / (hashlib.sha1(url.encode()).hexdigest() + '.pdf')
    if not f.exists():
        hote = urllib.parse.urlsplit(url).netloc
        attente = _dernier.get(hote, 0) + delai - time.time()
        if attente > 0:
            time.sleep(attente)
        req = urllib.request.Request(url, headers={'User-Agent': UA})
        with urllib.request.urlopen(req, timeout=60, context=SSL) as r:
            f.write_bytes(r.read())
        _dernier[hote] = time.time()
    args = ['pdftotext', '-layout', str(f), '-'] if layout else ['pdftotext', str(f), '-']
    return subprocess.run(args, capture_output=True, text=True, check=True).stdout


def texte(fragment):
    """HTML → texte sur une ligne."""
    t = re.sub(r'<br\s*/?>', ', ', fragment or '')
    t = html.unescape(re.sub(r'<[^>]+>', ' ', t))
    return re.sub(r'\s+', ' ', t).strip(' ,')


def geocoder(adresse, code_postal=None):
    """Base Adresse Nationale → (lat, lon, precision) ; None si rien de fiable."""
    adresse = re.sub(r'\s+', ' ', adresse or '').strip()[:200]  # l'API refuse (400) les requêtes > 200 caractères
    if len(adresse) < 3:
        return None
    params = {'q': adresse, 'limit': 1}
    if code_postal:
        params['postcode'] = code_postal
    # Géoplateforme IGN : successeur d'api-adresse.data.gouv.fr, même format de réponse.
    url = 'https://data.geopf.fr/geocodage/search?' + urllib.parse.urlencode(params)
    try:
        d = json.loads(telecharger(url, delai=0.1))
    except urllib.error.HTTPError:  # code postal invalide, requête refusée
        return None
    if not d.get('features'):
        return None
    f = d['features'][0]
    lon, lat = f['geometry']['coordinates']
    precision = {'housenumber': 'adresse', 'street': 'rue', 'locality': 'lieu-dit'}.get(f['properties']['type'], 'commune')
    return lat, lon, precision


def commune_du_point(lat, lon):
    """Géocodage inverse (Géoplateforme IGN) : (code postal, commune) du point, ou ('', '').
    Index « address » d'abord ; hors des zones adressées (montagne, maquis), index « poi » (communes)."""
    for index in ('address', 'poi'):
        url = 'https://data.geopf.fr/geocodage/reverse?' + urllib.parse.urlencode({'lat': lat, 'lon': lon, 'index': index, 'limit': 1})
        try:
            d = json.loads(telecharger(url, delai=0.1))
        except urllib.error.HTTPError:
            continue
        if d.get('features'):
            p = d['features'][0]['properties']
            un = lambda v: (v[0] if isinstance(v, list) and v else v) or ''
            cp, commune = un(p.get('postcode')), un(p.get('city'))
            if commune:
                return cp, commune
    return '', ''


def ecrire(aop, producteurs, source):
    sortie = RACINE / 'data' / f'producteurs-{aop}.json'
    sortie.write_text(json.dumps({'aop': aop, 'source': source, 'date': AUJOURDHUI, 'producteurs': producteurs}, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'{aop} : {len(producteurs)} producteurs → {sortie.relative_to(RACINE)}')


def type_de(nom, defaut='fermier'):
    """Type de producteur deviné du nom quand la source ne le donne pas."""
    n = nom.lower()
    if re.search(r'fruiti[eè]re|coop[ée]rative|\bcoop\b|\bscaf?\b|union laiti|\beurial\b|\bsodiaal\b|isigny', n):
        return 'cooperative'
    if re.search(r'affin|caves?\b', n):
        return 'affineur'
    if re.search(r'fromageri|laiterie|\bsa\b|\bsas\b|\bsarl\b|industri', n):
        return 'fromager'
    if re.search(r'ferme|gaec|earl|\bscea\b|ch[eè]vrerie|bergerie|domaine|mas\b', n):
        return 'fermier'
    return defaut


def fiche(aop, ident, nom, type_, source, fiche_source, *, adresse='', code_postal='', commune='', lat=None, lon=None,
          site='', telephone='', email='', horaires='', description='', image=''):
    """Producteur au format commun. Sans coordonnées dans la source : géocodage BAN de l'adresse,
    à défaut centre de la commune (precision 'commune')."""
    precision = 'source'
    if not lat or not lon:  # absentes, ou (0, 0) laissé par la source
        lat = lon = None
    if lat is None or lon is None:
        g = geocoder(' '.join(x for x in [adresse, code_postal, commune] if x), code_postal or None) if adresse else None
        if not g and commune:
            if code_postal:
                g = geocoder(f'{code_postal} {commune}', code_postal) or geocoder(commune)
            else:  # commune seule : homonymes possibles ailleurs en France, on la cherche dans l'aire de l'AOP
                g = commune_de_l_aire(aop, commune)
            g = g and (g[0], g[1], 'commune')
        lat, lon, precision = g if g else (None, None, 'non géocodé')
    slug = re.sub(r'[^a-z0-9]+', '-', ident.lower()).strip('-')
    # Réseaux sociaux et annuaires : pas le site du producteur.
    if re.search(r'facebook\.com|instagram\.com|twitter\.com|x\.com/|linkedin\.com|youtube\.com|tiktok\.com|google\.[a-z]+/maps|goo\.gl', site or ''):
        site = ''
    return {
        'id': f'{aop}-{slug}', 'nom': nom, 'aop': aop, 'type': type_,
        'adresse': adresse, 'code_postal': code_postal, 'commune': commune,
        'lat': lat, 'lon': lon, 'precision': precision,
        'site': site, 'url_boutique': '', 'telephone': telephone, 'email': email,
        'horaires': horaires, 'description': description, 'image': image,
        'fiche_source': fiche_source, 'source': source, 'date': AUJOURDHUI,
    }


_aires = None


def commune_de_l_aire(aop, commune):
    """Centre d'une commune de l'aire de l'AOP (communes-aires-ao.csv de l'INAO), par son nom ; sinon None.
    Évite de placer « Avèze » dans le Gard quand le producteur de Fourme d'Ambert est à Avèze (Puy-de-Dôme)."""
    import csv
    import unicodedata
    global _aires
    norm = lambda s: re.sub(r'[^a-z]+', ' ', unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower()).strip()
    if _aires is None:
        ref = {a['slug']: a for a in json.loads((RACINE / 'data' / 'aop.json').read_text())['aop']}
        par_aire = {}
        with open(RACINE / 'data' / 'sources' / 'inao' / 'communes-aires-ao.csv', encoding='latin-1') as f:
            for r in csv.DictReader(f, delimiter=';'):
                nom = f"{r['Art'].strip('()')} {r['Commune']}".replace("' ", "'").strip() if r['Art'] else r['Commune']
                par_aire.setdefault(r['Aire géographique'].strip(), []).append((nom, r['CI']))
        _aires = {s: next((par_aire[n] for n in [a['appellation'], *a['appellation'].split(' ou ')] if n in par_aire), [])
                  for s, a in ref.items()}
    cible = norm(commune)
    for nom, insee in _aires.get(aop, []):
        if norm(nom) == cible or norm(nom).replace(' ', '') == cible.replace(' ', ''):
            url = 'https://data.geopf.fr/geocodage/search?' + urllib.parse.urlencode({'q': nom, 'citycode': insee, 'type': 'municipality', 'limit': 1})
            try:
                d = json.loads(telecharger(url, delai=0.1))
            except urllib.error.HTTPError:
                return None
            if d.get('features'):
                lon, lat = d['features'][0]['geometry']['coordinates']
                return lat, lon, 'commune'
    return None


def cp_commune(texte_adresse):
    """« 705 route du Saix, 74360 La Chapelle d'Abondance » → (adresse, code postal, commune)."""
    m = re.search(r'^(.*?)[,\s]*\b(\d{5})\s+(.+?)\s*$', texte_adresse or '')
    if not m:
        return texte_adresse or '', '', ''
    return m.group(1).strip(' ,–-'), m.group(2), m.group(3).strip(' ,')


def jsonld(h):
    """Objets JSON-LD d'une page (listes aplaties), JSON invalides ignorés."""
    out = []
    for m in re.finditer(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', h, re.S):
        try:
            d = json.loads(m.group(1), strict=False)
        except ValueError:
            continue
        for x in d if isinstance(d, list) else d.get('@graph', [d]) if isinstance(d, dict) else []:
            if isinstance(x, dict):
                out.append(x)
    return out


def wpgmp(h):
    """Marqueurs d'une carte « WP Google Map » (extension WordPress wpgmp) embarquée dans la page :
    objet passé à `.maps({…})` (versions Gold) ou `window.wpgmp.mapdataN = "<base64>"` (version 4)."""
    import base64
    out = []
    for m in re.finditer(r'\.maps\((\{.*?\})\)\.data\("wpgmp_maps"\)', h, re.S):
        out += json.loads(m.group(1)).get('places', [])
    for m in re.finditer(r'wpgmp\.mapdata\d+\s*=\s*"([A-Za-z0-9+/=]+)"', h):
        out += json.loads(base64.b64decode(m.group(1))).get('places', [])
    return out
