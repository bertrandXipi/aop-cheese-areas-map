# French AOP cheese areas map

**Live map: https://bertrandxipi.github.io/aop-cheese-areas-map/** (deep link: `?aop=ossau-iraty`)

![The 47 French AOP cheeses and their geographic areas, coloured by milk](docs/preview.png)

The 47 French cheeses with a protected designation of origin (AOP) and the official geographic area of each,
built only from the open data of INAO, the French institute that manages these designations.
Filter by milk (cow, goat, sheep), click an area or a name to see its type of cheese, its number of municipalities
and the INAO regional office. Where areas overlap (they often do in the Massif Central and the Alps), the sheet
lists every designation under the click.

## What is in this repository

| Path | Role |
|---|---|
| `scripts/collecte/aop.py` | Builds `data/aop.json` from the INAO "référentiel des produits SIQO" (cheese class, AOP sign) and the file of municipalities per area. Milk is inferred from the INAO category and, for the four exceptions, from the specification. Asserts exactly 47 AOP and unique slugs. |
| `scripts/collecte/zones.sh` | Downloads the INAO area boundaries (shapefile, all designations including wine), keeps the 47 cheese AOP by `id_denomination`, dissolves, simplifies with mapshaper in two passes (so arcs of discarded wine areas do not constrain the simplification) and writes `data/zones-aop.geojson` (~0.7 MB). |
| `scripts/collecte/commun.py` | Shared helpers: polite cached downloads, PDF text, address geocoding with the French national address base (BAN), reverse geocoding. |
| `data/` | The 47 designations and their 47 areas, ready to use. |
| `docs/` | The static viewer served by GitHub Pages (MapLibre GL, OpenFreeMap basemap, no key, no build). |

Note: the INAO reference counts **47** cheese AOP, not the 46 often quoted.

## What is not in this repository, and why

The private project goes further: a collector per producers' syndicate website (about 30 scripts, one per site
template), 1,461 producers across 44 AOP geocoded with the BAN, online-shop detection, and an interactive map
with collision-aware pins and density circles. Those producer lists and operator data are **not published**:
the reuse rights of each syndicate's list have not been verified. The interactive front end is also left out,
because it was built as a reimplementation of a third-party map product. The viewer in `docs/` is a small
standalone page written for this release.

## Run

```bash
npm install                        # mapshaper
cd scripts/collecte
python3 aop.py                     # data/aop.json (downloads the INAO CSVs into data/sources/)
./zones.sh                         # data/zones-aop.geojson
cd ../.. && cp data/aop.json data/zones-aop.geojson docs/ && python3 -m http.server -d docs 8000
```

## Data and licences

- INAO, "Référentiel des produits sous signe officiel d'identification de la qualité et de l'origine (SIQO)",
  "Aires géographiques des AOC/AOP" and "Délimitation des aires géographiques des SIQO", on data.gouv.fr,
  Licence Ouverte / Etalab 2.0.
- Basemap: OpenFreeMap, © OpenMapTiles, © OpenStreetMap contributors (ODbL).
- Code: MIT.

## Human x AI

Bertrand chose the subject (French AOP cheeses as a reusable dataset for food e-commerce and regional
storytelling), the pilot-first approach (three AOP before the 47), the rule "source and date on every record" and
what may or may not be published. Claude Code agents wrote the INAO pipeline, the collectors and the checks;
the standalone viewer in `docs/` was written by an agent for this public release.
