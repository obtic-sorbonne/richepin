# Richepin — Réception critique de Jean Richepin (1849-1926)

**Richepin** est une chaîne de traitement et une nouvelle version d'Ariane, interface de fouille et de lecture de textes, pour l'édition, l'indexation et l'exploration de la réception critique de Jean Richepin. Le corpus réunit près de 700 textes critiques parus dans la presse, rassemblés dans le cadre de la thèse de Justine Richard (Université de Caen Normandie, 2024). L'épisode de *La Chanson des gueux* (1876) y est représenté par 68 textes.

Projet ObTIC – Sorbonne Université, avec l'Université de Lorraine et l'Université de Reims Champagne-Ardenne.

---

## Présentation du projet

Le corpus est encodé en XML-TEI, en recueils annuels : un fichier par année, avec un `<div>` par article. Le recueil de 1876 est aussi découpé en un fichier par article (`1876_1.xml` à `1876_68.xml`). Chaque article est décrit par ses métadonnées (auteur, titre, périodique, lieu, date, page, source).

Les jugements critiques sont annotés phrase par phrase. Chaque jugement reçoit une valeur et une cible :

| Dimension | Valeurs |
|---|---|
| Valeur | valorisation / dévalorisation |
| Cible | œuvre / personne / les deux / autre |

L'accord et le désaccord, les émotions et la source du jugement ne sont pas annotés à ce stade. L'annotation du recueil de 1876 est en cours ; la grille et son évaluation sont décrites dans l'article associé (Alrahabi, Duverne et Richard, *Humanités numériques*, n° 16, à paraître).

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
Les données du corpus sont diffusées sous licence CC BY-NC 4.0

