#!/bin/sh
# Lance l'interface Richepin sur http://localhost:8000 (Python 3 requis)
cd "$(dirname "$0")"
( sleep 1; command -v open >/dev/null && open http://localhost:8000/ || xdg-open http://localhost:8000/ ) >/dev/null 2>&1 &
python3 -m http.server 8000
