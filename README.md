# Richepin — Corpus critique de Jean Richepin (1876–1977)

**Richepin** est une chaîne de traitement et une interface web pour l'édition, l'indexation et l'exploration de la réception critique de Jean Richepin : les comptes rendus parus dans la presse au moment du scandale de *La Chanson des gueux* (1876), puis la réception critique ultérieure, jusqu'en 1977.

Projet ObTIC – Sorbonne Université, avec l'Université de Lorraine et l'Université de Reims Champagne-Ardenne.

---

## Présentation du projet

Le corpus est encodé en XML-TEI. Chaque article est décrit par ses métadonnées (auteur, titre, périodique, lieu, date, page, source) et annoté selon trois catégories de jugement :

| Catégorie | Valeurs |
|---|---|
| Évaluation | appréciation / dépréciation |
| Positionnement | accord / désaccord |
| Argumentation | accusation / défense |

L'interface permet la lecture des articles annotés, la recherche plein texte, le filtrage par métadonnées et par annotations, des visualisations (chronologie, réseau des critiques, carte) et l'interrogation du corpus par un LLM.

---

## Structure du dépôt

```
richepin/
├── index.html                    # Interface web
├── corpus/
│   ├── liste.json                # Liste des fichiers TEI chargés par l'interface
│   └── tei/                      # Articles XML-TEI (source des données)
├── assets/
│   ├── img/                      # Images du site
│   └── logos/                    # Logos des partenaires
├── templates/
│   └── model_article.xml         # Modèle d'encodage TEI d'un article
├── scripts/
│   └── generer_liste_corpus.py   # Met à jour corpus/liste.json
├── run.bat / run.sh              # Lancement local (serveur web Python)
└── README.md
```

---

## Source des données

L'interface ne contient aucune donnée. Au chargement, elle lit `corpus/liste.json`, puis chacun des fichiers XML-TEI de `corpus/tei/`, qu'elle analyse directement dans le navigateur : métadonnées, texte, vers cités, annotations `<seg ana>`.

Pour ajouter un article : déposer le fichier dans `corpus/tei/`, puis lancer

```bash
python scripts/generer_liste_corpus.py
```

---

## Lancement

Les navigateurs interdisent la lecture de fichiers voisins quand une page est ouverte par double-clic. Il faut donc passer par un serveur web :

- en local : `run.bat` (Windows) ou `./run.sh` (Mac, Linux), puis http://localhost:8000/ ;
- en ligne : GitHub Pages (branche `main`, dossier racine) ou un hébergement Huma-Num.

---

## Encodage TEI

Les métadonnées sont lues dans `teiHeader/fileDesc/sourceDesc/bibl` (voir `templates/model_article.xml`). Les balises `<keywords>` du format Métopes ne sont pas utilisées. Pour les fichiers pas encore mis au modèle, l'interface reconstitue les métadonnées à partir du `<head>` de l'article.

Les annotations sont encodées par `<seg ana="#…">`, en renvoyant à la `<taxonomy>` déclarée dans `encodingDesc/classDecl`.

---

## Interrogation par LLM

L'interface reprend le module de [Risala](https://github.com/obtic-sorbonne/risala) : Claude (API Anthropic), Mistral, un serveur local compatible OpenAI (Ollama) ou un LLM personnalisé. La clé d'API reste enregistrée dans le navigateur de l'utilisateur.

---

## Contact

Motasem Alrahabi motasem.alrahabi@sorbonne-universite.fr

## Licence
MIT © 2026 Motasem Alrahabi

