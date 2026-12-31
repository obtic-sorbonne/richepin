"""Découpage en phrases commun à l'annotation et à l'évaluation.

Règle du guide : une phrase s'arrête à la première ponctuation forte
(. ! ? …) ou au retour à la ligne ; le point-virgule et les deux-points
ne la coupent pas. Les abréviations courantes (M., MM., Mme, p., initiales)
ne coupent pas non plus. Les lignes sans lettre (« *** ») ne sont pas des phrases.
"""
import re

ABREV = {"m", "mm", "mme", "mmes", "mlle", "mlles", "mgr", "st", "ste", "p", "pp",
         "t", "vol", "cf", "etc", "dr", "me", "n", "no", "chap", "éd", "ed", "fr", "c"}

# ponctuation forte suivie d'espaces puis d'un début de phrase plausible
_FIN = re.compile(r'([.!?…]+[»")\]]?)(\s+)(?=[«"(\[—–\-A-ZÀ-ÖØ-Þ0-9])')


def _est_abreviation(texte, pos_point):
    """Vrai si le point en pos_point termine une abréviation ou une initiale."""
    debut = pos_point
    while debut > 0 and (texte[debut - 1].isalpha()):
        debut -= 1
    mot = texte[debut:pos_point]
    if not mot:
        return False
    if len(mot) == 1 and mot.isupper():      # initiale : « P. Bourget »
        return True
    return mot.lower() in ABREV


def decouper(texte):
    """Renvoie une liste de (debut, fin, phrase) avec les positions dans texte."""
    phrases = []
    pos = 0
    for bloc in re.finditer(r'[^\n]+', texte):          # le retour à la ligne coupe
        b_debut, b_texte = bloc.start(), bloc.group()
        courant = 0
        for m in _FIN.finditer(b_texte):
            ponct = m.group(1)
            if ponct.startswith('.') and len(ponct.rstrip('»")]')) == 1 \
                    and _est_abreviation(b_texte, m.start(1)):
                continue
            fin = m.end(1)
            _ajoute(phrases, b_texte, b_debut, courant, fin)
            courant = m.end()
        _ajoute(phrases, b_texte, b_debut, courant, len(b_texte))
    return phrases


def _ajoute(phrases, bloc, decalage, d, f):
    seg = bloc[d:f]
    gauche = len(seg) - len(seg.lstrip())
    droite = len(seg.rstrip())
    if any(ch.isalpha() for ch in seg):          # « *** » et autres séparateurs ignorés
        phrases.append((decalage + d + gauche, decalage + d + droite, seg.strip()))


def phrase_de(phrases, position):
    """Indice de la phrase qui contient la position (caractère)."""
    for i, (d, f, _) in enumerate(phrases):
        if d <= position < f:
            return i
    # position dans un blanc entre deux phrases : on prend la suivante
    for i, (d, f, _) in enumerate(phrases):
        if position < d:
            return i
    return len(phrases) - 1
