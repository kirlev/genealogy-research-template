#!/bin/sh
# Builds the family website from the tables of this research. It only reads them.
#   sh "family site/site.sh" everyone x.html   the whole site as one file, with everyone in the tree, living people too.
#                                              For this computer only
#   sh "family site/site.sh" file x.html       the same, only with people and pictures marked for sharing
#   sh "family site/site.sh" preview           opens the shared version on this computer: http://localhost:8080/tree
#   sh "family site/site.sh" build folder      what would go online
# None of these puts anything online. The files have no sign-in: never upload them.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd); code="${SITE_CODE:-$here/family site/code}"
[ -f "$code/package.json" ] || { echo "The website code is missing. From the template run: python3 new-family.py --update-site \"$here\""; exit 1; }
command -v node >/dev/null || { echo "Node 22 or newer is needed: https://nodejs.org"; exit 1; }
out=${2:-}; case "$out" in ""|/*) ;; *) out="$PWD/$out";; esac
case "${1:-}" in everyone|file|build) [ -n "$out" ] || { echo "Say where to write, as in the examples at the top of this file"; exit 1; };; preview) ;; *) sed -n '2,8p' "$0"; exit 1;; esac
[ -f "$code/node_modules/.package-lock.json" ] || (cd "$code" && npm ci --no-audit --no-fund)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT INT TERM
all=; [ "$1" != everyone ] || all=--everyone
cd "$code"
node tools/import-pack.mjs --adapter records-csv --records "$here/records" --people "$here/people" --content "$here/family site/content" --out "$work/pack" $all
case "$1" in
  preview) npm run -s build:web; node tools/dev-server.mjs --pack "$work/pack" --port "${PORT:-8080}";;
  build) node tools/build-pack.mjs --pack "$work/pack" --out "$out"; echo "Written to $out";;
  *) npm run -s build:web; node tools/build-pack.mjs --pack "$work/pack" --out "$work/build" $all; node tools/one-file.mjs --build "$work/build" --out "$out";;
esac
