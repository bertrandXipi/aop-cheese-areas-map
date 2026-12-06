#!/usr/bin/env bash
# Zones d'appellation (open data INAO, « Délimitation des aires géographiques des SIQO ») → data/zones-aop.geojson
# Toutes les AOP de data/aop.json (scripts/collecte/aop.py), jointes par id_denomination.
# Usage : scripts/collecte/zones.sh [simplification, défaut 2%]
set -euo pipefail
cd "$(dirname "$0")/../.."
SIMPLIFY="${1:-2%}"
SRC=data/sources/inao
URL=https://static.data.gouv.fr/resources/delimitation-des-aires-geographiques-des-siqo/20261019-213522/2026-10-19-delim-aire-geographique-shp.zip
mkdir -p "$SRC"
[ -f "$SRC/aires-siqo-shp.zip" ] || curl -sL -o "$SRC/aires-siqo-shp.zip" "$URL"
[ -d "$SRC/aires-siqo" ] || unzip -oq "$SRC/aires-siqo-shp.zip" -d "$SRC/aires-siqo"
IDS=$(node -e 'process.stdout.write(JSON.stringify(require("./data/aop.json").aop.map((a) => a.id_denomination)))')
# Deux passes : -simplify travaille sur tous les arcs du fichier, même ceux écartés par -filter
# (1 852 aires, vins compris) — on isole d'abord les AOP voulues.
node_modules/.bin/mapshaper "$SRC"/aires-siqo/*.shp encoding=utf8 \
  -filter "$IDS.includes(id_denom) && signe === 'AOC'" -o "$SRC/aires-selection.shp"
node_modules/.bin/mapshaper "$SRC/aires-selection.shp" encoding=utf8 \
  -dissolve id_denom copy-fields=denom,categorie \
  -simplify "$SIMPLIFY" keep-shapes -proj wgs84 \
  -o precision=0.0002 format=geojson data/zones-aop.geojson
