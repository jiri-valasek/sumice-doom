#!/bin/bash
# Postaví demo: mapa + textury -> dist/sumice-demo.pk3
set -e
cd "$(dirname "$0")"
python3 tools/build_map.py
python3 tools/make_textures.py
python3 tools/build_pk3.py
cp build/sumice.pk3 dist/sumice-demo.pk3
echo "hotovo: dist/sumice-demo.pk3"
