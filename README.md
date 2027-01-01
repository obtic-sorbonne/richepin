# Richepin — Réception critique de Jean Richepin (1849-1926)

Consulter le corpus en ligne : [obtic-sorbonne.github.io/richepin](https://obtic-sorbonne.github.io/richepin/) 

Corpus, annotations et expériences consacrés à la réception critique de Jean Richepin. Le corpus réunit près de 700 textes critiques parus dans la presse, rassemblés dans le cadre de la thèse de Justine Richard (Université de Caen Normandie, 2024). L'épisode de *La Chanson des gueux* (1876) y est représenté par 68 textes.

Projet ObTIC – Sorbonne Université, avec l'Université de Lorraine et l'Université de Reims Champagne-Ardenne.

---

## Structure du dépôt

```
richepin/
├── corpus/
│   ├── liste.json        # Liste des fichiers TEI
│   └── tei/              # Articles XML-TEI
├── annotations/          # Annotation manuelle de 1876 et arbitrage
├── experiences/          # Scripts, prédictions des modèles, évaluation, figures
└── README.md
```

---

## Corpus

Le corpus est encodé en XML-TEI, en recueils annuels : un fichier par année, avec un `<div>` par article. Le recueil de 1876 est aussi découpé en un fichier par article (`1876_1.xml` à `1876_68.xml`). Chaque article est décrit par ses métadonnées (auteur, titre, périodique, lieu, date, page, source).

## Annotation

Les jugements critiques sont annotés phrase par phrase. Chaque jugement reçoit une valeur et une cible :

| Dimension | Valeurs |
|---|---|
| Valeur | valorisation / dévalorisation |
| Cible | œuvre / personne / les deux / autre |

L'accord et le désaccord, les émotions et la source du jugement ne sont pas annotés à ce stade. Les annotations sont encodées par `<seg ana="#…">` ou `<s ana="#…">`, en renvoyant à la `<taxonomy>` déclarée dans l'en-tête. 
Le recueil de 1876 est annoté : 15 textes à la main, avec arbitrage, et les 53 autres automatiquement par Mistral Medium.

L'échantillon annoté et son évaluation se trouvent dans `annotations/` et `experiences/`.

---

## Article associé

Alrahabi, M., Duverne, C. et Richard, J., « Des contraintes aux découvertes : le bricolage numérique comme démarche d'analyse de la réception critique de Jean Richepin », *Humanités numériques*, n° 16, soumis. 

Les dossiers `annotations/` et `experiences/` permettent d'en reproduire les résultats.

## Contact

Motasem Alrahabi motasem.alrahabi@sorbonne-universite.fr

## Licence

Les données (corpus et annotations) sont diffusées sous licence CC BY-NC 4.0. Les scripts sont sous licence MIT.
