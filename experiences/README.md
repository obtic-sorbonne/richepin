# Expériences : annotation automatique et évaluation

Scripts et sorties qui produisent les résultats de l'article (sections 5.5 et 6.2).

## Contenu

| Élément | Rôle |
|---|---|
| `phrases.py` | Découpage des textes en phrases |
| `annoter_llm.py` | Annotation par un modèle de langue (zero-shot ou few-shot), via OpenRouter |
| `evaluation.py` | Accord entre annotatrices, scores des systèmes, tests de McNemar |
| `figures.py` | Comptes par période et figures 3 et 4 de l'article |
| `input/` | Échantillon (15 textes), corpus de 1876 (68 textes, avec date, période et périodique) et vers cités |
| `output_*/` | Prédictions des huit systèmes sur l'échantillon (Mistral Small, Medium, Large en ZSL et FSL ; règles Textolab avec et sans inversion de la négation) |
| `output_EVAL/` | Résultats de l'évaluation (`synthese.csv`, `evaluation.txt`) |
| `application_1876/` | Prédictions de Mistral Medium few-shot sur les 68 textes |
| `figures/` | Figures 3 et 4 et comptes par période |

## Reproduire l'évaluation

```
python evaluation.py --gold ../annotations/export_labelstudio_1876.json --arbitrage ../annotations/Arbitrage_desaccords_1876.xlsx --ref arbitrage --alias arbitre=annotatrice_A --a annotatrice_A --b annotatrice_B
```

Résultat attendu : macro-F1 de 0,583 pour Mistral Medium few-shot (voir `output_EVAL/synthese.csv`).

## Reproduire les figures

```
python figures.py
```

## Relancer un modèle

La clé d'API se place dans un fichier `.env` (jamais déposé), avec la variable `API_KEY` ; le modèle se choisit avec `MODELE` (par exemple `mistralai/mistral-medium-3-5`).

```
python annoter_llm.py --mode fsl --entree ./input/corpus_1876_complet.json --vers ./input/vers_cites_1876_complet.json --sortie ./application_1876
```

À température nulle, une nouvelle exécution peut différer légèrement : sur les 15 textes de l'échantillon, 6 ont reçu des prédictions un peu différentes lors de la relance. Les sorties déposées ici sont celles de l'article.

Les prédictions des règles proviennent de Textolab (https://github.com/obtic-sorbonne/textolab).
