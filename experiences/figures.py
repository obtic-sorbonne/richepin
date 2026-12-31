"""Section 6.2 : comptes par période et figures 3-4 (Mistral Medium few-shot, 68 textes de 1876).
Pour les 15 textes de l'échantillon, on garde les prédictions évaluées (output_FSL_mistral-medium-3-5).
Usage : python figures.py"""
import json, importlib.util
from collections import Counter, defaultdict
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
import phrases as ph
spec = importlib.util.spec_from_file_location("ev", "evaluation.py"); ev = importlib.util.module_from_spec(spec); spec.loader.exec_module(ev)

corpus = json.load(open("input/corpus_1876_complet.json", encoding="utf-8"))
vers = json.load(open("input/vers_cites_1876_complet.json", encoding="utf-8"))
ev.VERS = {t["data"]["fichier"]: ev.indices_vers(ph.decouper(t["data"]["text"]), vers.get(t["data"]["fichier"], ())) for t in corpus}
_, S = ev.lire_systeme("application_1876/predictions_FSL_mistral-medium-3-5.json")
_, ech = ev.lire_systeme("output_FSL_mistral-medium-3-5/predictions_FSL_mistral-medium-3-5.json")
S.update(ech)
periode = {t["data"]["fichier"]: t["data"]["periode"] for t in corpus}

C = defaultdict(Counter)
for f, sets in S.items():
    c = C[periode[f]]
    for s in sets:
        if s is None: continue
        c["n"] += 1
        for v in {l.split("/")[0] for l in s}: c[v] += 1
        for l in s: c["c_" + l.split("/")[1]] += 1; c["j"] += 1
json.dump(C, open("figures/comptes_par_periode.json", "w"), ensure_ascii=False, indent=1)

BLUE, RED, TXT, TX2 = "#257de0", "#ec4647", "#191919", "#666666"
per = ["P1", "P2", "P3", "P4", "P5"]
lab = {"P1": "Parution\n20 mai – 24 juin", "P2": "Saisie\n25 – 27 juin", "P3": "Condamnation\n15 – 31 juillet",
       "P4": "Audience\n26 – 28 août", "P5": "Incarcération\nseptembre"}
plt.rcParams.update({"font.size": 10})

fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=200)
y = range(len(per))[::-1]
for yi, p in zip(y, per):
    c = C[p]; n = c["n"]; v = 100 * c["valorisation"] / n; d = 100 * c["devalorisation"] / n
    ax.barh(yi, v, color=BLUE, height=0.55); ax.barh(yi, -d, color=RED, height=0.55)
    ax.text(v + 1, yi, f"{v:.0f} %", va="center", color=TXT, fontsize=9)
    ax.text(-d - 1, yi, f"{d:.0f} %", va="center", ha="right", color=TXT, fontsize=9)
    ax.text(48, yi, f"{n} phr.", va="center", ha="right", color=TX2, fontsize=8)
ax.set_yticks(list(y)); ax.set_yticklabels([lab[p] for p in per], fontsize=8.5)
ax.axvline(0, color="#999", lw=0.8); ax.set_xlim(-50, 50)
ax.set_xticks([-40, -20, 0, 20, 40]); ax.set_xticklabels(["40 %", "20 %", "0", "20 %", "40 %"], color=TX2, fontsize=8)
for s in ["top", "right", "left"]: ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color("#ccc"); ax.tick_params(axis="y", length=0)
ax.text(-25, len(per) - 0.35, "Dévalorisation", ha="center", color=RED, fontsize=9, weight="bold")
ax.text(25, len(per) - 0.35, "Valorisation", ha="center", color=BLUE, fontsize=9, weight="bold")
ax.set_ylim(-0.6, len(per) - 0.1)
plt.tight_layout(); plt.savefig("figures/Figure_3_valeur_par_periode.png"); plt.close()

cat = [("c_oeuvre", "Œuvre", "#257de0"), ("c_personne", "Personne", "#f47230"), ("c_les-deux", "Les deux", "#00b894"), ("c_autre", "Autre", "#f2a600")]
fig, ax = plt.subplots(figsize=(7.2, 2.9), dpi=200)
pp = ["P1", "P3", "P5"]
for yi, p in zip(range(3)[::-1], pp):
    c = C[p]; j = c["j"]; x = 0
    for k, l, col in cat:
        w = 100 * c[k] / j
        if w <= 0: continue
        ax.barh(yi, w - 0.6, left=x, color=col, height=0.55)
        if w >= 7: ax.text(x + w / 2, yi, f"{w:.0f} %", ha="center", va="center", color=TXT if col == "#f2a600" else "white", fontsize=8.5, weight="bold")
        x += w
    ax.text(101, yi, f"{j} jug.", va="center", color=TX2, fontsize=8)
ax.set_yticks(range(3)[::-1]); ax.set_yticklabels([lab[p] for p in pp], fontsize=8.5)
ax.set_xlim(0, 110); ax.set_xticks([])
for s in ["top", "right", "left", "bottom"]: ax.spines[s].set_visible(False)
ax.tick_params(axis="y", length=0)
ax.legend([plt.Rectangle((0, 0), 1, 1, color=col) for _, _, col in cat], [l for _, l, _ in cat], ncol=4, loc="upper center", bbox_to_anchor=(0.45, 1.2), frameon=False, fontsize=8.5)
plt.tight_layout(); plt.savefig("figures/Figure_4_cible_par_periode.png"); plt.close()
for p in per + ["hors"]: print(p, dict(C[p]))
