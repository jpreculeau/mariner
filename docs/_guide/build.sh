#!/bin/sh
#
# Makes the guide Meepearl carries with it, in both languages, into the built
# page: run once the page is built, with docs/requirements.txt installed.
#
#   docs/_guide/build.sh [FOLDER]      frontend/dist/guide unless said
set -eu
docs=$(cd "$(dirname "$0")/.." && pwd)
to=${1:-$docs/../frontend/dist/guide}
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
for lang in en fr; do
  from=$docs
  [ "$lang" = en ] || from=$docs/$lang
  sphinx-build -q -b guide -n -W --keep-going -E -c "$docs/_guide" \
    -D "language=$lang" -d "$scratch/$lang" "$from" "$to/$lang"
done
# Compressed beside them, as the build of the page does with its own files
# (frontend/vite.config.ts): the server sends these to who accepts them.
# -n: no date in them, two builds give the same.
find "$to" -type f \( -name '*.json' -o -name '*.html' \) -exec gzip -9 -n -k -f {} +
