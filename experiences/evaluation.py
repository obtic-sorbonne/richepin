"""Évaluation phrase par phrase : accord entre annotatrices et scores des systèmes.

Usage :
    # accord entre les deux annotatrices (export JSON de Label Studio)
    python "3 Evaluation.py" --gold ./input/export_labelstudio.json

    # scores des systèmes par rapport à la référence
    python "3 Evaluation.py" --gold ./input/export_labelstudio.json \
        --systeme ./output_ZSL_mistral-small-2603/predictions_ZSL_mistral-small-2603.json \
        --systeme ...

    # sans --systeme : tous les fichiers ./output_*/predictions_*.json sont évalués
    python "3 Evaluation.py" --gold ./input/export_labelstudio.json

Référence (--ref) :
    accord      (défaut) phrases où les deux annotatrices ont exactement les mêmes étiquettes ;
                les autres sont écartées, en attendant l'arbitrage
    arbitrage   accord des deux annotatrices + décisions de l'arbitre lues dans le fichier
                --arbitrage (tableau des désaccords rempli) : toutes les phrases sont évaluées
    <nom>       les annotations d'une annotatrice donnée (e-mail ou identifiant Label Studio)

Tableau des désaccords à arbitrer :
    python "3 Evaluation.py" --gold ./input/export_labelstudio.json --tableau

Vers cités : les phrases listées dans ./input/vers_cites.json (option --vers) sont exclues
de l'accord et des scores, comme dans annoter_llm.py (602 phrases - 205 vers = 397).
Annotations « skipped » (was_cancelled) : conservées, signalées dans le rapport.
Alias (--alias ancien=nouveau) : une annotation faite sous un autre compte compte pour
une annotatrice (ex. --alias motasem.alrahabi@sorbonne-universite.fr=c30duverne@gmail.com).

Chaque surlignage est rattaché à la phrase où il commence (même découpage que
annoter_llm.py) : les limites exactes du passage ne comptent pas.
Résultats affichés et enregistrés dans ./output_EVAL/ : evaluation.txt (détail)
et synthese.csv (un système par ligne, pour le tableau de l'article).
"""
import argparse
import csv
import glob
import json
import math
import os
from collections import Counter, defaultdict
from itertools import product

from sklearn.metrics import cohen_kappa_score

import phrases as ph

VALEURS = ["valorisation", "devalorisation"]
CIBLES = ["oeuvre", "personne", "les-deux", "autre"]
COMBOS = [f"{v}/{c}" for v, c in product(VALEURS, CIBLES)]


# --------------------------------------------------------------------------- lecture
VERS = {}      # {fichier: indices (à partir de 0) des phrases qui sont des vers cités}


def charger_vers(chemin):
    try:
        return {f: set(v) for f, v in json.load(open(chemin, encoding="utf-8")).items()}
    except FileNotFoundError:
        print(f"(pas de fichier {chemin} : les vers cités ne sont pas exclus)")
        return {}


def indices_vers(decoupe, lignes_vers):
    """Même règle que annoter_llm.py, indices à partir de 0."""
    return {i for i, (_, _, p) in enumerate(decoupe)
            if any(p == v or p in v for v in lignes_vers)}


def jugements(result):
    """Regroupe les résultats Label Studio par région : (start, valeur, cible)."""
    reg = defaultdict(dict)
    for r in result or []:
        v = r.get("value", {})
        g = reg[r.get("id")]
        g.setdefault("start", v.get("start"))
        if r.get("from_name") == "valeur" and v.get("labels"):
            g["valeur"] = v["labels"][0]
        if r.get("from_name") == "cible" and v.get("choices"):
            g["cible"] = v["choices"][0]
    return [(g["start"], g["valeur"], g.get("cible", "?"))
            for g in reg.values() if g.get("valeur") and g.get("start") is not None]


def par_phrase(texte, juges, fichier=None):
    """Un ensemble d'étiquettes « valeur/cible » par phrase ; None pour un vers cité."""
    decoupe = ph.decouper(texte)
    sets = [set() for _ in decoupe]
    for start, v, c in juges:
        sets[ph.phrase_de(decoupe, start)].add(f"{v}/{c}")
    for i in VERS.get(fichier, set()):
        sets[i] = None
    return sets


def nom(ann):
    cb = ann.get("completed_by")
    if isinstance(cb, dict):
        return cb.get("email") or str(cb.get("id"))
    return str(cb)


def lire_gold(chemin, alias=None):
    """{fichier: {annotatrice: [sets par phrase]}}, et la liste des annotations « skipped »."""
    alias = alias or {}
    taches = json.load(open(chemin, encoding="utf-8"))
    gold, passes = {}, []
    for t in taches:
        f = t["data"].get("fichier", str(t.get("id")))
        gold[f] = {}
        for a in t.get("annotations", []):
            n = alias.get(nom(a), nom(a))
            if a.get("was_cancelled"):   # Skip cliqué par erreur : l'annotation est gardée
                passes.append((f, n))
            gold[f][n] = par_phrase(t["data"]["text"], jugements(a.get("result")), f)
    return gold, passes, {t["data"].get("fichier", str(t.get("id"))): t["data"]["text"]
                          for t in taches}


def lire_systeme(chemin):
    taches = json.load(open(chemin, encoding="utf-8"))
    out, version = {}, "?"
    for t in taches:
        f = t["data"].get("fichier", str(t.get("id")))
        preds = t.get("predictions") or []
        if preds:
            version = preds[0].get("model_version", version)
            out[f] = par_phrase(t["data"]["text"], jugements(preds[0].get("result")), f)
    return version, out


# --------------------------------------------------------------------------- accord
def accord(gold, a, b, lignes):
    """Kappa de Cohen phrase par phrase, pour chaque étiquette (présente / absente)."""
    pa, pb = [], []
    for f, ann in gold.items():
        if a in ann and b in ann:
            for x, y in zip(ann[a], ann[b]):
                if x is not None:            # vers cités exclus
                    pa.append(x); pb.append(y)
    n = len(pa)
    lignes.append(f"\nACCORD ENTRE ANNOTATRICES ({a} / {b}) sur {n} phrases")
    lignes.append(f"{'étiquette':<30}{'kappa':>8}{'A':>6}{'B':>6}")
    for lab in VALEURS + COMBOS:
        if "/" in lab:
            xa = [lab in s for s in pa]; xb = [lab in s for s in pb]
        else:
            xa = [any(e.startswith(lab + "/") for e in s) for s in pa]
            xb = [any(e.startswith(lab + "/") for e in s) for s in pb]
        k = cohen_kappa_score(xa, xb) if len(set(xa + xb)) > 1 else float("nan")
        lignes.append(f"{lab:<30}{k:>8.3f}{sum(xa):>6}{sum(xb):>6}")
    cat_a = ["|".join(sorted(s)) or "aucun" for s in pa]
    cat_b = ["|".join(sorted(s)) or "aucun" for s in pb]
    lignes.append(f"{'phrase entière (ensemble)':<30}{cohen_kappa_score(cat_a, cat_b):>8.3f}")
    lignes.append(f"{'accord brut (ensemble identique)':<30}"
                  f"{sum(x == y for x, y in zip(cat_a, cat_b)) / n:>8.1%}")


def lire_arbitrage(chemin):
    """{(fichier, numéro de phrase): set d'étiquettes} depuis le tableau rempli (.xlsx)."""
    from openpyxl import load_workbook
    ws = load_workbook(chemin, read_only=True)["Arbitrage"]
    lignes = ws.iter_rows(values_only=True)
    entete = [str(c or "").strip() for c in next(lignes)]
    col = {h: i for i, h in enumerate(entete)}
    out, manquants = {}, []
    for r in lignes:
        if not r or r[col["Fichier"]] is None:
            continue
        cle = (r[col["Fichier"]], int(r[col["Phrase n°"]]))
        plusieurs = (r[col["Plusieurs jugements"]] or "").strip() if "Plusieurs jugements" in col else ""
        v = (r[col["Arbitrage valeur"]] or "").strip()
        c = (r[col["Arbitrage cible"]] or "").strip()
        if plusieurs:                       # « valorisation/oeuvre ; devalorisation/personne »
            out[cle] = {e.strip() for e in plusieurs.replace(",", ";").split(";") if e.strip()}
        elif v == "aucun":
            out[cle] = set()
        elif v in VALEURS and c in CIBLES:
            out[cle] = {f"{v}/{c}"}
        else:
            manquants.append(cle)
    return out, manquants


def reference(gold, ref, a, b, arbitrage=None):
    """{fichier: [set ou None (phrase écartée)]}"""
    out = {}
    for f, ann in gold.items():
        if ref in ("accord", "arbitrage"):
            if a in ann and b in ann:
                out[f] = [x if x == y else None for x, y in zip(ann[a], ann[b])]
                if ref == "arbitrage":
                    for i in range(len(out[f])):
                        if out[f][i] is None and ann[a][i] is not None \
                                and (f, i + 1) in arbitrage:
                            out[f][i] = arbitrage[(f, i + 1)]
        elif ref in ann:
            out[f] = ann[ref]
    return out


def tableau(gold, textes, a, b, chemin):
    """Tableau des désaccords (phrases hors vers) à remplir par l'arbitre."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation
    wb = Workbook(); ws = wb.active; ws.title = "Arbitrage"
    ws.append(["N°", "Fichier", "Phrase n°", "Phrase", "Annotatrice A", "Annotatrice B",
               "Arbitrage valeur", "Arbitrage cible", "Plusieurs jugements", "Commentaire"])
    n = 0
    for f, ann in gold.items():
        if a not in ann or b not in ann:
            continue
        decoupe = ph.decouper(textes[f])
        for i, (x, y) in enumerate(zip(ann[a], ann[b])):
            if x is None or x == y:
                continue
            n += 1
            ws.append([n, f, i + 1, decoupe[i][2], " + ".join(sorted(x)) or "—",
                       " + ".join(sorted(y)) or "—", None, None, None, None])
    jaune = PatternFill("solid", fgColor="FFFF00")
    for row in ws.iter_rows():
        for c in row:
            c.font = Font(name="Arial", size=10, bold=c.row == 1)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if c.row > 1 and c.column in (7, 8, 9):
                c.fill = jaune
    for lettre, w in zip("ABCDEFGHIJ", [5, 15, 9, 70, 28, 28, 16, 14, 30, 30]):
        ws.column_dimensions[lettre].width = w
    ws.freeze_panes = "E2"
    dv1 = DataValidation(type="list", formula1='"aucun,valorisation,devalorisation"', allow_blank=True)
    dv2 = DataValidation(type="list", formula1='"oeuvre,personne,les-deux,autre"', allow_blank=True)
    ws.add_data_validation(dv1); ws.add_data_validation(dv2)
    dv1.add(f"G2:G{n + 1}"); dv2.add(f"H2:H{n + 1}")
    aide = wb.create_sheet("Mode d'emploi")
    for t in [f"Annotatrice A : {a} ; annotatrice B : {b}. Vers cités exclus.",
              "Remplir les colonnes jaunes. Un seul jugement : G (valeur) et H (cible). "
              "Aucun jugement : G = aucun, H vide.",
              "Plusieurs jugements dans la phrase : remplir seulement I, au format "
              "valorisation/oeuvre ; devalorisation/personne",
              "Exemple : G = devalorisation, H = personne."]:
        aide.append([t])
    aide.column_dimensions["A"].width = 120
    wb.save(chemin)
    return n


# --------------------------------------------------------------------------- scores
def scores(ref, sys_, lignes, titre):
    gold_l, pred_l, cles = [], [], []
    for f, rs in ref.items():
        if f not in sys_:
            lignes.append(f"  (texte sans prédiction : {f})")
            continue
        for i, (g, p) in enumerate(zip(rs, sys_[f])):
            if g is not None:
                gold_l.append(g); pred_l.append(p); cles.append((f, i))
    n = len(gold_l)
    lignes.append(f"\n{titre} : {n} phrases évaluées")
    lignes.append(f"{'étiquette':<30}{'P':>7}{'R':>7}{'F1':>7}{'VP':>5}{'FP':>5}{'FN':>5}")
    f1s = {}
    for lab in VALEURS + COMBOS:
        if "/" in lab:
            test = lambda s: lab in s
        else:
            test = lambda s: any(e.startswith(lab + "/") for e in s)
        vp = sum(test(g) and test(p) for g, p in zip(gold_l, pred_l))
        fp = sum(not test(g) and test(p) for g, p in zip(gold_l, pred_l))
        fn = sum(test(g) and not test(p) for g, p in zip(gold_l, pred_l))
        P = vp / (vp + fp) if vp + fp else 0.0
        R = vp / (vp + fn) if vp + fn else 0.0
        F = 2 * P * R / (P + R) if P + R else 0.0
        f1s[lab] = F
        lignes.append(f"{lab:<30}{P:>7.3f}{R:>7.3f}{F:>7.3f}{vp:>5}{fp:>5}{fn:>5}")
    lignes.append(f"{'macro-F1 (valeur)':<30}{(f1s['valorisation'] + f1s['devalorisation']) / 2:>21.3f}")
    sans_cible = all(e.endswith("/?") for p in pred_l for e in p)   # règles : pas de cible
    macro_c = None if sans_cible else sum(f1s[c] for c in COMBOS) / len(COMBOS)
    if macro_c is not None:
        lignes.append(f"{'macro-F1 (valeur + cible)':<30}{macro_c:>21.3f}")
    val = lambda s: {e.split("/")[0] for e in s}
    exact = [val(g) == val(p) for g, p in zip(gold_l, pred_l)]      # valeur seule : comparable aux règles
    lignes.append(f"{'phrases exactes (valeur)':<30}{sum(exact) / n if n else 0:>21.1%}")
    resume = {"phrases": n, "F1_valorisation": f1s["valorisation"],
              "F1_devalorisation": f1s["devalorisation"],
              "macro_F1": (f1s["valorisation"] + f1s["devalorisation"]) / 2,
              "macro_F1_cible": macro_c if macro_c is not None else "",
              "phrases_exactes_valeur": sum(exact) / n if n else 0.0}
    return dict(zip(cles, exact)), resume


def mcnemar(d1, d2, n1, n2, lignes):
    communes = d1.keys() & d2.keys()  # mêmes phrases pour les deux systèmes
    e1 = [d1[k] for k in communes]; e2 = [d2[k] for k in communes]
    b = sum(x and not y for x, y in zip(e1, e2))
    c = sum(y and not x for x, y in zip(e1, e2))
    k, n = min(b, c), b + c
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1.0
    lignes.append(f"\nMcNEMAR (valeur) {n1} vs {n2} : {b} phrases justes seulement pour {n1}, "
                  f"{c} seulement pour {n2}, p = {p:.4f} (test exact)")


# --------------------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", required=True, help="export JSON de Label Studio")
    ap.add_argument("--systeme", action="append", default=[], help="fichier de prédictions (défaut : tous les ./output_*/predictions_*.json)")
    ap.add_argument("--ref", default="accord")
    ap.add_argument("--a", default=None, help="annotatrice A (sinon la première trouvée)")
    ap.add_argument("--b", default=None, help="annotatrice B")
    ap.add_argument("--sortie", default="./output_EVAL")
    ap.add_argument("--vers", default="./input/vers_cites.json", help="vers cités à exclure")
    ap.add_argument("--alias", action="append", default=[], help="ancien=nouveau (compte d'annotation)")
    ap.add_argument("--arbitrage", default="./input/Arbitrage_desaccords_1876.xlsx", help="tableau des désaccords rempli")
    ap.add_argument("--tableau", action="store_true", help="écrit le tableau des désaccords et s'arrête")
    x = ap.parse_args()

    global VERS
    vers_cites = charger_vers(x.vers)
    if vers_cites:
        t0 = json.load(open(x.gold, encoding="utf-8"))
        VERS = {t["data"]["fichier"]: indices_vers(ph.decouper(t["data"]["text"]),
                                                    vers_cites.get(t["data"]["fichier"], ()))
                for t in t0 if t["data"].get("fichier")}
    alias = dict(s.split("=", 1) for s in x.alias)
    gold, passes, textes = lire_gold(x.gold, alias)
    noms = Counter(n for ann in gold.values() for n in ann)
    a = x.a or (noms.most_common(2)[0][0] if noms else None)
    b = x.b or (noms.most_common(2)[1][0] if len(noms) > 1 else None)
    lignes = [f"Textes : {len(gold)} ; annotatrices : {dict(noms)}"]
    if passes:
        lignes.append(f"Annotations « skipped » conservées : {passes}")
    if x.tableau:
        os.makedirs(x.sortie, exist_ok=True)
        chemin = os.path.join(x.sortie, "Arbitrage_desaccords_1876.xlsx")
        print(f"{tableau(gold, textes, a, b, chemin)} phrases en désaccord -> {chemin}")
        return
    if a and b:
        accord(gold, a, b, lignes)
    arb = None
    if x.ref == "arbitrage":
        arb, manquants = lire_arbitrage(x.arbitrage)
        lignes.append(f"Arbitrage : {len(arb)} décisions lues dans {x.arbitrage}")
        if manquants:
            lignes.append(f"ATTENTION, {len(manquants)} lignes non arbitrées (phrases écartées) : {manquants[:10]}")
    ref = reference(gold, x.ref, a, b, arb)
    systemes = x.systeme or sorted(glob.glob("./output_*/predictions_*.json"))
    exacts, synthese = [], []
    for chemin in systemes:
        version, s = lire_systeme(chemin)
        version = version.split("/")[-1]
        ex, resume = scores(ref, s, lignes, f"SYSTÈME {version} (référence : {x.ref})")
        exacts.append((version, ex))
        synthese.append({"systeme": version, **resume})
    if synthese:
        lignes.append(f"\nSYNTHÈSE (référence : {x.ref})")
        lignes.append(f"{'système':<34}{'phrases':>8}{'F1 val.':>9}{'F1 déval.':>10}{'macro-F1':>10}"
                      f"{'F1 cible':>10}{'exactes':>9}")
        for r in synthese:
            mc = f"{r['macro_F1_cible']:>10.3f}" if r["macro_F1_cible"] != "" else f"{'—':>10}"
            lignes.append(f"{r['systeme']:<34}{r['phrases']:>8}{r['F1_valorisation']:>9.3f}"
                          f"{r['F1_devalorisation']:>10.3f}{r['macro_F1']:>10.3f}{mc}{r['phrases_exactes_valeur']:>9.1%}")
    for i in range(len(exacts)):
        for j in range(i + 1, len(exacts)):
            mcnemar(exacts[i][1], exacts[j][1], exacts[i][0], exacts[j][0], lignes)

    os.makedirs(x.sortie, exist_ok=True)
    texte = "\n".join(lignes)
    print(texte)
    open(os.path.join(x.sortie, "evaluation.txt"), "w", encoding="utf-8").write(texte + "\n")
    if synthese:
        with open(os.path.join(x.sortie, "synthese.csv"), "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(synthese[0]))
            w.writeheader()
            for r in synthese:
                w.writerow({k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()})


if __name__ == "__main__":
    main()