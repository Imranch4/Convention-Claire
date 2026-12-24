"""
Les recherches « mots-clés » et « sens » SANS base de données, pour la démo en ligne.

Les données viennent des fichiers créés par src/exporter_donnees.py (dossier donné par la
variable CONVENTION_DONNEES). Tout est gardé en mémoire : 1 207 morceaux, moins de 10 Mo.

Différences avec la version PostgreSQL (src/recherche.py) :
- mots-clés : les mots des morceaux sont ceux calculés par PostgreSQL ; les mots de la
  question sont calculés ici de la même façon (sans accents, racine française, sans mots
  vides). Le classement utilise la formule BM25, pas ts_rank_cd : l'ordre peut changer
  un peu, d'où une nouvelle évaluation de la recherche (docs/10_interface.md).
- sens : calcul exact sur tous les morceaux (PostgreSQL utilise un index approché).
"""

from __future__ import annotations

import json
import math
import os
import re
import unicodedata
from datetime import date
from functools import lru_cache
from pathlib import Path

import numpy as np
import snowballstemmer

CANDIDATS = 50  # comme dans src/recherche.py
BM25_K1, BM25_B = 1.2, 0.75  # réglages habituels de BM25

_racine = snowballstemmer.stemmer("french")


def actif() -> bool:
    """Vrai si l'application tourne sur les fichiers exportés (démo en ligne)."""
    return bool(os.getenv("CONVENTION_DONNEES"))


def _sans_accents(mot: str) -> str:
    """Comme l'extension unaccent de PostgreSQL : « é » -> « e », « œ » -> « oe »."""
    mot = mot.replace("œ", "oe").replace("æ", "ae")
    return "".join(c for c in unicodedata.normalize("NFKD", mot) if not unicodedata.combining(c))


def racine(mot: str, exceptions: dict[str, str] | None = None) -> str:
    """Racine française d'un mot sans accents. Quelques mots (« époux », « française »…)
    ont une autre racine dans la version de PostgreSQL : on la prend dans `exceptions`."""
    if exceptions and mot in exceptions:
        return exceptions[mot]
    return _racine.stemWord(mot)


def mots_question(texte: str, mots_vides: frozenset[str], exceptions: dict[str, str] | None = None) -> list[str]:
    """
    Les mots-clés d'une question, comme to_tsvector('francais', …) puis le filtre de
    src/recherche.py : mots en minuscules, sans accents, réduits à leur racine française,
    sans mots vides. Les mots mêlant chiffres et lettres (« 13e ») et les nombres restent tels quels.
    """
    resultat = []
    for mot in _decouper(texte.lower()):
        if any(c.isdigit() for c in mot):
            lexeme = mot
        else:
            mot = _sans_accents(mot)
            if mot in mots_vides:
                continue
            lexeme = racine(mot, exceptions)
        # Comme dans src/recherche.py : on retire les racines qui sont elles-mêmes des mots vides
        if lexeme and lexeme not in mots_vides and lexeme not in resultat:
            resultat.append(lexeme)
    return resultat


# Comme le découpage de PostgreSQL : un mot composé (« peut-il ») donne le mot entier ET
# ses parties ; un nombre comme « 3.1 » ou « 2/12 » reste entier.
_MORCEAUX_TEXTE = re.compile(r"(?P<compose>[^\W\d_]+(?:-[^\W\d_]+)+)|(?P<nombre>\d+(?:[./]\d+)+)|(?P<mot>[^\W_]+)")


def _decouper(texte: str) -> list[str]:
    mots = []
    for m in _MORCEAUX_TEXTE.finditer(texte):
        if m.group("compose"):
            mots.append(m.group("compose"))
            mots.extend(m.group("compose").split("-"))
        else:
            mots.append(m.group())
    return mots


class Donnees:
    def __init__(self, dossier: Path):
        self.morceaux = json.loads((dossier / "morceaux.json").read_text(encoding="utf-8"))
        self.vecteurs = np.load(dossier / "vecteurs.npy")
        self.info = json.loads((dossier / "info.json").read_text(encoding="utf-8"))
        self.mots_vides = frozenset(self.info["mots_vides"])
        self.racines_pg = self.info.get("racines_pg", {})
        if len(self.morceaux) != len(self.vecteurs):
            raise ValueError("morceaux.json et vecteurs.npy n'ont pas le même nombre de lignes")
        # Pour BM25 : dans combien de morceaux apparaît chaque mot, et longueur de chaque morceau
        self.longueurs = [sum(m["mots"].values()) for m in self.morceaux]
        self.longueur_moyenne = sum(self.longueurs) / len(self.longueurs)
        self.nb_morceaux_avec: dict[str, int] = {}
        for m in self.morceaux:
            for mot in m["mots"]:
                self.nb_morceaux_avec[mot] = self.nb_morceaux_avec.get(mot, 0) + 1


@lru_cache(maxsize=1)
def donnees() -> Donnees:
    return Donnees(Path(os.environ["CONVENTION_DONNEES"]))


def date_donnees() -> str:
    return donnees().info["date_donnees"]


def _resultats(indices_scores: list[tuple[int, float]], nb: int) -> list:
    """Garde le premier morceau de chaque article, jusqu'à nb articles (comme _par_article)."""
    from recherche import Resultat  # import ici : recherche.py importe ce module

    d = donnees()
    vus, resultats = set(), []
    for i, score in indices_scores:
        m = d.morceaux[i]
        if m["article_id"] in vus:
            continue
        vus.add(m["article_id"])
        resultats.append(Resultat(m["article_id"], m["num"], m["titre"], m["texte_titre"], m["sections"],
                                  m["etendu"], date.fromisoformat(m["date_fin"]), m["url"], m["texte"],
                                  score=float(score)))
        if len(resultats) == nb:
            break
    return resultats


def recherche_mots_cles(question: str, nb: int = 5) -> list:
    """Un morceau est trouvé s'il contient au moins un mot de la question ; classement BM25."""
    d = donnees()
    mots = mots_question(question, d.mots_vides, d.racines_pg)
    n = len(d.morceaux)
    scores = []
    for i, m in enumerate(d.morceaux):
        score = 0.0
        for mot in mots:
            tf = m["mots"].get(mot)
            if not tf:
                continue
            df = d.nb_morceaux_avec[mot]
            idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
            score += idf * tf * (BM25_K1 + 1) / (
                tf + BM25_K1 * (1 - BM25_B + BM25_B * d.longueurs[i] / d.longueur_moyenne))
        if score > 0:
            scores.append((i, score))
    scores.sort(key=lambda x: x[1], reverse=True)
    return _resultats(scores[:CANDIDATS], nb)


def recherche_sens(question: str, nb: int = 5, vecteur: list[float] | None = None) -> list:
    """Les morceaux dont le vecteur est le plus proche de celui de la question (cosinus exact)."""
    from config import vecteurs

    d = donnees()
    q = np.asarray(vecteur or vecteurs([question])[0], dtype=np.float32)
    q /= np.linalg.norm(q)
    similarites = d.vecteurs @ q
    ordre = np.argsort(-similarites)[:CANDIDATS]
    return _resultats([(int(i), float(similarites[i])) for i in ordre], nb)
