"""Annotation du jugement critique par un grand modèle de langue (zero-shot / few-shot).

Usage :
    python "1 Zero_Shot.py"            (= python annoter_llm.py --mode zsl)
    python "2 Few_Shot.py"             (= python annoter_llm.py --mode fsl)
    python annoter_llm.py --mode zsl --simuler    # test sans appel d'API
Entrée par défaut : ./input/echantillon_1876_principal.json

Variables d'environnement (fichier .env, jamais partagé) :
    API_KEY           clé de l'API (OpenRouter, Mistral ou autre service au format OpenAI)
    MODELE            version exacte du modèle (ex. une version datée de Mistral Small ;
                      éviter les alias « -latest », qui changent sans prévenir)
    RAISONNEMENT      facultatif : low, medium ou high (Mistral Large 4 exige au moins low) ;
                      absent : réglage par défaut du modèle
    BASE_URL          https://openrouter.ai/api/v1 pour OpenRouter ;
                      https://api.mistral.ai/v1 pour l'API Mistral ; pour un modèle local
                      servi par Ollama ou vLLM : http://localhost:11434/v1, etc.

Sorties, dans output_ZSL_<modèle>/ ou output_FSL_<modèle>/ :
    predictions_ZSL_<modèle>.json / predictions_FSL_<modèle>.json
                                   les 15 tâches avec leurs prédictions, à importer
                                   dans un projet Label Studio À PART
    reponses_brutes.jsonl          la réponse du modèle pour chaque texte
    erreurs.jsonl                  les textes en échec (jamais comptés comme « sans jugement »)
    config.json                    modèle, mode, température, date : à citer dans l'article
"""
import argparse
import json
import os
import random
import string
import sys
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_random_exponential

import phrases as ph

load_dotenv()
MODELE = os.getenv("MODELE", "mistral-small-latest")
RAISONNEMENT = os.getenv("RAISONNEMENT", "").strip().lower()
BASE_URL = os.getenv("BASE_URL", "https://openrouter.ai/api/v1")
TEMPERATURE = 0.0
VALEURS = {"valorisation", "devalorisation"}
CIBLES = {"oeuvre", "personne", "les-deux", "autre"}

# --------------------------------------------------------------------------- consigne
CONSIGNE = """Tu es un expert de la critique littéraire française du XIXe siècle.
On te donne un article de presse de 1876 sur Jean Richepin, découpé en phrases numérotées.
Ta tâche : repérer tous les jugements critiques qu'il contient.

DÉFINITIONS
- Un jugement attribue une qualité positive ou négative à une cible.
- valeur : "valorisation" (qualité positive : appréciation, éloge…) ou "devalorisation"
  (qualité négative : dépréciation, critique, accusation, suspicion…). C'est le sens du
  passage qui décide, pas le mot.
- cible :
  "oeuvre"    = une œuvre de Richepin, son style, ses vers, ses personnages (les gueux du recueil) ;
  "personne"  = Richepin lui-même, son caractère, sa vie, sa posture, ou un groupe qui l'inclut ;
  "les-deux"  = l'œuvre et l'homme dans le même jugement ;
  "autre"     = toute autre cible, quand ni Richepin ni son œuvre ne sont visés
                (un autre critique, les juges, une école, une époque, le public).

RÈGLES
- Une phrase peut contenir aucun, un ou plusieurs jugements.
- Jugements rapportés : on annote aussi les jugements que le critique rapporte (citations
  d'un autre critique, propos d'un avocat, d'un juge, du parquet, de Richepin lui-même).
  La valeur et la cible sont celles du jugement rapporté, même si le critique ne le partage pas.
- Ironie : on retient le sens réel, pas le sens apparent.
- Négation : « pas mauvais du tout » est une valorisation.
- Implicite : on retient un jugement clair même sans mot évaluatif.
- "personne" désigne uniquement Richepin (ou un groupe qui l'inclut). Toute autre personne
  jugée (un critique, un juge, le père de Richepin, un journaliste) relève de "autre".
- On n'annote pas :
  * les phrases marquées "(vers cité)" : ce sont les vers de Richepin, pas des jugements ;
  * les informations factuelles, y compris les comptes rendus judiciaires (une saisie, une
    condamnation, un appel ne sont pas des jugements critiques) ;
  * les émotions qui ne qualifient rien ;
  * l'accord ou le désaccord en tant que tels (mais un critique qui en attaque un autre =
    devalorisation, cible "autre").
- Pour chaque jugement, recopie dans "passage" le plus long extrait de la phrase qui porte
  ce seul jugement, mot pour mot.

FORMAT DE RÉPONSE
Réponds uniquement par un objet JSON :
{"jugements": [{"phrase": <numéro>, "valeur": "...", "cible": "...", "passage": "..."}]}
S'il n'y a aucun jugement : {"jugements": []}"""

# --------------------------------------------------------------------------- exemples (few-shot)
# Tous tirés de textes HORS de l'échantillon évalué (Banville, Veuillot, Aϕ, Fouquier, Boubée,
# Figaro du 16 juillet, Petite Gironde du 25 juin) pour éviter toute fuite.
EXEMPLES = [
    (["Non, M. Jean Richepin n'a pas inventé un art nouveau, et ce qu'il fait c'est simplement de la poésie, telle qu'elle a existé depuis Orphée jusqu'à Victor Hugo ; seulement il la fait très bien.",
      "Son vers est plein, ferme, sonore."],
     [{"phrase": 1, "valeur": "valorisation", "cible": "oeuvre", "passage": "seulement il la fait très bien"},
      {"phrase": 2, "valeur": "valorisation", "cible": "oeuvre", "passage": "Son vers est plein, ferme, sonore."}]),
    (["A la place de M. de Marcère et même de M. Gambetta, nous prendrions garde à ces paysanneries, qui pourraient devenir des Marseillaises plus efficaces que la vieille, laquelle a fait son temps."],
     [{"phrase": 1, "valeur": "devalorisation", "cible": "oeuvre", "passage": "nous prendrions garde à ces paysanneries, qui pourraient devenir des Marseillaises plus efficaces que la vieille"}]),
    (["M. Richepin peut alors se féliciter du résultat : il a fait les dupes qu'il voulait.",
      "Son livre se vend et son absinthe lui est assurée pour cet été."],
     [{"phrase": 1, "valeur": "devalorisation", "cible": "personne", "passage": "M. Richepin peut alors se féliciter du résultat : il a fait les dupes qu'il voulait."},
      {"phrase": 2, "valeur": "devalorisation", "cible": "personne", "passage": "Son livre se vend et son absinthe lui est assurée pour cet été."}]),
    (["Il a publié un roman, un drame en cinq actes et en vers, et trois volumes de vers, les Caresses, les Blasphèmes, la Mer.",
      "On attend toujours le chef-d'œuvre espéré, presque promis.",
      "Je ne veux parler ici que de M. Richepin poète."],
     [{"phrase": 2, "valeur": "devalorisation", "cible": "oeuvre", "passage": "On attend toujours le chef-d'œuvre espéré, presque promis."}]),
    (["La condamnation de M. Jean Richepin, auteur de la Chanson des Gueux, inspire à M. Francisque Sarcey un petit article qui ne manque pas de brio.",
      "D'abord que M. Sarcey et ses pareils ne sont pas absolument dans le vrai quand ils nous veulent présenter les hommes de l'ancien régime et les lois d'avant 89 comme si étroitement et violemment hostiles à toutes sortes d'expansions et de libertés."],
     [{"phrase": 1, "valeur": "valorisation", "cible": "autre", "passage": "un petit article qui ne manque pas de brio"},
      {"phrase": 2, "valeur": "devalorisation", "cible": "autre", "passage": "M. Sarcey et ses pareils ne sont pas absolument dans le vrai"}]),
    (["La presse s'est occupée, il y a quelques semaines, de la Chanson des Gueux, dont l'auteur est M. Richepin.",
      "Le parquet a pensé que des considérations de morale publique s'opposaient à la mise en vente de cet ouvrage, et, après en avoir fait opérer la saisie, il a cité M. Richepin devant le tribunal de police correctionnelle, sous la prévention d'outrages aux bonnes mœurs.",
      "M. Richepin ne s'est pas présenté.",
      "Le tribunal, sur les réquisitions de M. le substitut Bloch, l'a condamné par défaut à un mois de prison et cinq cents francs d'amende."],
     [{"phrase": 2, "valeur": "devalorisation", "cible": "oeuvre", "passage": "Le parquet a pensé que des considérations de morale publique s'opposaient à la mise en vente de cet ouvrage"}]),
    (["Le moraliste du XIXe Siècle compare les magistrats de l'ancien régime aux magistrats du régime actuel, et sa conclusion est que les vieux magistrats avaient plus d'esprit que leurs successeurs."],
     [{"phrase": 1, "valeur": "valorisation", "cible": "autre", "passage": "les vieux magistrats avaient plus d'esprit"},
      {"phrase": 1, "valeur": "devalorisation", "cible": "autre", "passage": "plus d'esprit que leurs successeurs"}]),
    (["Paris, 24 juin, 8h. matin.",
      "La police a saisi la deuxième édition de l'ouvrage intitulé La Chanson des Gueux, par M. Jean Richepin."],
     []),
]


def charger_vers(chemin):
    """Vers de Richepin cités dans chaque texte (balises <quote> du TEI)."""
    try:
        return {f: set(v) for f, v in json.load(open(chemin, encoding="utf-8")).items()}
    except FileNotFoundError:
        print(f"(pas de fichier {chemin} : les vers cités ne seront pas marqués)")
        return {}


def numeroter(liste, vers=()):
    """Phrases numérotées ; les vers cités sont marqués pour le modèle."""
    return "\n".join(f"[{i}] (vers cité) {p}" if i in vers else f"[{i}] {p}"
                     for i, p in enumerate(liste, 1))


def indices_vers(decoupe, lignes_vers):
    """Numéros (à partir de 1) des phrases qui sont des vers cités ou en font partie."""
    return {i for i, (_, _, p) in enumerate(decoupe, 1)
            if any(p == v or p in v for v in lignes_vers)}


def messages_pour(texte_numerote, mode):
    msgs = [{"role": "system", "content": CONSIGNE}]
    if mode == "fsl":
        for phrases_ex, reponse in EXEMPLES:
            msgs.append({"role": "user", "content": numeroter(phrases_ex)})
            msgs.append({"role": "assistant",
                         "content": json.dumps({"jugements": reponse}, ensure_ascii=False)})
    msgs.append({"role": "user", "content": texte_numerote})
    return msgs


# --------------------------------------------------------------------------- appel du modèle
def client():
    from openai import OpenAI          # l'API Mistral suit le format OpenAI
    cle = os.getenv("API_KEY") or os.getenv("OPENROUTER_API_KEY") or os.getenv("MISTRAL_API_KEY")
    if not cle:
        sys.exit("Clé manquante : mettre API_KEY=... dans le fichier .env.")
    return OpenAI(api_key=cle, base_url=BASE_URL)


@retry(wait=wait_random_exponential(min=1, max=60), stop=stop_after_attempt(4), reraise=True)
def appeler(cli, msgs):
    rep = cli.chat.completions.create(
        model=MODELE, messages=msgs, temperature=TEMPERATURE,
        response_format={"type": "json_object"}, max_tokens=32000,
        # RAISONNEMENT=low|medium|high : effort de raisonnement imposé (Large 4 l'exige,
        # au moins « low ») ; vide : réglage par défaut du modèle, rien n'est envoyé
        extra_body={"reasoning": {"effort": RAISONNEMENT}} if RAISONNEMENT else None)
    contenu = rep.choices[0].message.content
    fin = rep.choices[0].finish_reason
    if not contenu:  # réponse vide (incident chez le fournisseur) : on réessaie
        raise ValueError(f"réponse vide (finish_reason={fin})")
    try:  # réponse coupée ou JSON mal formé : on réessaie aussi
        json.loads(contenu)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON illisible après 4 essais : {e} (finish_reason={fin})")
    return contenu


# --------------------------------------------------------------------------- conversion
def rid():
    return "".join(random.choices(string.ascii_letters + string.digits, k=10))


def valider(jug, n_phrases, vers=()):
    """Garde les jugements bien formés et hors des vers cités ; renvoie (gardés, rejetés)."""
    ok, rejet = [], []
    for j in jug if isinstance(jug, list) else []:
        try:
            n = int(j.get("phrase"))
        except (TypeError, ValueError):
            rejet.append(j); continue
        if 1 <= n <= n_phrases and n not in vers and j.get("valeur") in VALEURS \
                and j.get("cible") in CIBLES:
            ok.append(j)
        else:
            rejet.append(j)
    return ok, rejet


def en_regions(texte, decoupe, jugements):
    """Transforme les jugements en régions Label Studio (étiquette + cible liées)."""
    result = []
    for j in jugements:
        d, f, phrase = decoupe[int(j["phrase"]) - 1]
        passage = (j.get("passage") or "").strip()
        pos = phrase.find(passage) if passage else -1
        if pos >= 0:                       # passage retrouvé mot pour mot dans la phrase
            start, end = d + pos, d + pos + len(passage)
        else:                              # sinon, la phrase entière
            start, end = d, f
        i = rid()
        commun = {"start": start, "end": end, "text": texte[start:end]}
        result.append({"id": i, "from_name": "valeur", "to_name": "texte", "type": "labels",
                       "value": {**commun, "labels": [j["valeur"]]}})
        result.append({"id": i, "from_name": "cible", "to_name": "texte", "type": "choices",
                       "value": {**commun, "choices": [j["cible"]]}})
    return result


# --------------------------------------------------------------------------- traitement
def traiter(tache, mode, cli, simuler, vers_cites):
    texte = tache["data"]["text"]
    decoupe = ph.decouper(texte)
    fichier = tache["data"].get("fichier", "?")
    vers = indices_vers(decoupe, vers_cites.get(fichier, ()))
    numerote = numeroter([p for _, _, p in decoupe], vers)
    if simuler:
        brut = json.dumps({"jugements": []})
    else:
        brut = appeler(cli, messages_pour(numerote, mode))
    try:
        jug = json.loads(brut).get("jugements", [])
    except (json.JSONDecodeError, AttributeError) as e:
        return fichier, None, brut, f"JSON illisible : {e}"
    ok, rejet = valider(jug, len(decoupe), vers)
    return fichier, (decoupe, ok, rejet), brut, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["zsl", "fsl"], default=os.getenv("MODE", "zsl"))
    ap.add_argument("--entree", default=os.getenv("INPUT_FILE", "./input/echantillon_1876_principal.json"), help="JSON Label Studio des tâches")
    ap.add_argument("--sortie", default=None)
    ap.add_argument("--simuler", action="store_true", help="aucun appel d'API (test)")
    ap.add_argument("--paralleles", type=int, default=2)
    ap.add_argument("--vers", default="./input/vers_cites.json", help="vers cités à ne pas annoter")
    a = ap.parse_args()

    taches = json.load(open(a.entree, encoding="utf-8"))
    nom_modele = MODELE.split("/")[-1].replace(":", "_")
    dossier = a.sortie or f"./output_{a.mode.upper()}_{nom_modele}"
    os.makedirs(dossier, exist_ok=True)
    cli = None if a.simuler else client()
    a.vers_cites = charger_vers(a.vers)
    version = f"{MODELE}-{a.mode}"

    with ThreadPoolExecutor(max_workers=a.paralleles) as ex:
        res = list(ex.map(lambda t: (t, *_sur(t, a, cli)), taches))

    sortie, n_jug, n_err = [], 0, 0
    with open(os.path.join(dossier, "reponses_brutes.jsonl"), "w", encoding="utf-8") as fb, \
         open(os.path.join(dossier, "erreurs.jsonl"), "w", encoding="utf-8") as fe:
        for tache, fichier, analyse, brut, err in res:
            fb.write(json.dumps({"fichier": fichier, "reponse": brut}, ensure_ascii=False) + "\n")
            t = {"data": tache["data"]}
            if err:
                n_err += 1
                fe.write(json.dumps({"fichier": fichier, "erreur": err}, ensure_ascii=False) + "\n")
            else:
                decoupe, ok, rejet = analyse
                if rejet:
                    fe.write(json.dumps({"fichier": fichier, "rejetes": rejet}, ensure_ascii=False) + "\n")
                n_jug += len(ok)
                t["predictions"] = [{"model_version": version,
                                     "result": en_regions(tache["data"]["text"], decoupe, ok)}]
            sortie.append(t)

    json.dump(sortie, open(os.path.join(dossier, f"predictions_{a.mode.upper()}_{nom_modele}.json"), "w",
                           encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump({"modele": MODELE, "base_url": BASE_URL, "mode": a.mode, "temperature": TEMPERATURE,
               "raisonnement": RAISONNEMENT or "défaut du modèle", "date": datetime.now().isoformat(timespec="seconds"), "taches": len(taches),
               "exemples_fsl": len(EXEMPLES) if a.mode == "fsl" else 0, "simulation": a.simuler},
              open(os.path.join(dossier, "config.json"), "w"), ensure_ascii=False, indent=1)
    print(f"{len(taches)} textes, {n_jug} jugements, {n_err} erreur(s) -> {dossier}/")


def _sur(tache, a, cli):
    try:
        return traiter(tache, a.mode, cli, a.simuler, a.vers_cites)
    except Exception as e:  # erreur d'API après les essais : consignée, jamais comptée comme 0
        return tache["data"].get("fichier", "?"), None, "", f"échec de l'appel : {e}"


if __name__ == "__main__":
    main()