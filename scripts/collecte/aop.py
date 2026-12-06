"""Référentiel des AOP fromagères → data/aop.json.
Source : INAO, « Référentiel des produits sous SIQO » (data.gouv.fr), classe UE « Fromages » ; nombre de communes
de chaque aire : INAO, « Aires géographiques des AOC/AOP » (communes-aires-ao.csv).
Le lait ne figure pas dans le référentiel : il se déduit de la catégorie (« Chèvre ») et, pour les quatre
exceptions, du cahier des charges."""
import csv
import json
import re
import unicodedata
import urllib.request
from pathlib import Path

from commun import AUJOURDHUI, RACINE, SSL

SRC = RACINE / 'data' / 'sources' / 'inao'
REF = SRC / 'ref-produits-siqo.csv'
REF_URL = 'https://static.data.gouv.fr/resources/referentiel-des-produits-sous-signe-officiel-didentification-de-la-qualite-et-de-lorigine-siqo/20251231-153733/2025-12-31-inao-ref-produit-siqo.csv'
COMMUNES = SRC / 'communes-aires-ao.csv'
COMMUNES_URL = 'https://static.data.gouv.fr/resources/aires-geographiques-des-aoc-aop/20251009-122320/2025-10-09-comagri-communes-aires-ao.csv'

# Cahiers des charges : laits autres que « vache » hors catégorie « Chèvre ».
LAIT = {'Roquefort': ['brebis'], 'Ossau-Iraty': ['brebis'], 'Brocciu ou Brocciu Corse': ['brebis', 'chèvre'], 'Brousse du Rove': ['chèvre']}
# Nom d'usage quand la première forme de l'appellation n'est pas la plus courante.
NOM = {'Chavignol ou Crottin de Chavignol': 'Crottin de Chavignol'}
PATE = {'Chèvre': 'Fromage de chèvre', 'autres fromages (frais, blanc, fondu...)': 'Fromage frais'}


def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def charger(chemin, url):
    if not chemin.exists():
        chemin.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(url, timeout=60, context=SSL) as r:
            chemin.write_bytes(r.read())


charger(REF, REF_URL)
charger(COMMUNES, COMMUNES_URL)
ref = [r for r in csv.DictReader(REF.open(encoding='utf-8-sig')) if r['signe_ue'].strip() == 'AOP' and r['classe_ue'] == 'Fromages']
communes = {}
for r in csv.DictReader(COMMUNES.open(encoding='latin-1'), delimiter=';'):
    communes.setdefault(r['Aire géographique'].strip(), set()).add(r['CI'])

aop = []
for r in sorted(ref, key=lambda r: slug(r['appellation'])):
    appellation = r['appellation'].strip()
    nom = NOM.get(appellation, appellation.split(' ou ')[0])
    # Le fichier des communes nomme l'aire tantôt par l'appellation complète, tantôt par l'une de ses formes.
    aire = next((communes[n] for n in [appellation, *appellation.split(' ou ')] if n in communes), None)
    assert aire, f'aire introuvable dans {COMMUNES.name} : {appellation}'
    aop.append({
        'slug': slug(nom),
        'nom': nom,
        'appellation': appellation,
        'lait': LAIT.get(appellation, ['chèvre'] if r['categorie'] == 'Chèvre' else ['vache']),
        'categorie': r['categorie'],
        'pate': PATE.get(r['categorie'], r['categorie']),
        'id_denomination': int(r['id_denomination_geo']),
        'communes': len(aire),
        'delegation_inao': re.sub(r'^\d+\s*', '', r['delegation_territoriale_inao']),
        'source': f"INAO — référentiel des produits SIQO ({r['date_extraction']})",
        'date': AUJOURDHUI,
    })

assert len(aop) == 47, f'{len(aop)} AOP fromagères (47 attendues)'
assert len({a['slug'] for a in aop}) == len(aop), 'slugs en double'
sortie = RACINE / 'data' / 'aop.json'
sortie.write_text(json.dumps({'source': REF_URL, 'date': AUJOURDHUI, 'aop': aop}, ensure_ascii=False, indent=1), encoding='utf-8')
print(f'{len(aop)} AOP → {sortie.relative_to(RACINE)}')
