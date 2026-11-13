#!/usr/bin/env python3
"""Met à jour corpus/liste.json : la liste des fichiers TEI que l'interface doit charger.

À relancer après chaque ajout ou suppression d'un fichier dans corpus/tei/.

Usage : python scripts/generer_liste_corpus.py
"""
import json
from pathlib import Path
from xml.etree import ElementTree as ET

racine = Path(__file__).resolve().parent.parent
dossier = racine / "corpus" / "tei"
fichiers, erreurs = [], []
for f in sorted(dossier.glob("*.xml")):
    try:
        ET.parse(f)
        fichiers.append(f.name)
    except ET.ParseError as e:
        erreurs.append(f"{f.name} : {e}")

(racine / "corpus" / "liste.json").write_text(json.dumps(fichiers, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(fichiers)} fichiers listés dans corpus/liste.json")
for e in erreurs:
    print("  ignoré (XML mal formé) —", e)
