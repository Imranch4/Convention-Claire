"""
Les 3 recherches de Convention Claire (étape 7).

- mots_cles : recherche plein texte de PostgreSQL (configuration « francais ») ;
- sens      : recherche par le sens avec pgvector (vecteurs bge-m3) ;
- hybride   : fusion des deux classements (Reciprocal Rank Fusion).

Chaque recherche renvoie des ARTICLES (pas des morceaux) : si plusieurs morceaux
d'un même article sont trouvés, on garde le mieux classé.

Utilisation :
    .venv\\Scripts\\python.exe src\\recherche.py "durée du préavis d'un cadre" --type hybride
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recherche_memoire  # noqa: E402
from config import connexion, vecteurs  # noqa: E402

TYPES = ("mots_cles", "sens", "hybride")
CANDIDATS = 50  # morceaux lus dans chaque recherche avant de regrouper par article
K_RRF = 60  # constante habituelle de la Reciprocal Rank Fusion
# Rubriques du conteneur cherchées. Exclues en V1 : « salaires » (20 grilles de 2001
# à 2025 toutes marquées en vigueur, décision de l'étape 8) et « extensions »
# (arrêtés administratifs, sans règle pour les salariés).
CATEGORIES_CHERCHEES = ["base", "attache"]


@dataclass
class Resultat:
    article_id: str
    num: str
    titre: str
    texte_titre: str
    sections: str
    etendu: bool | None
    date_fin: object
    url: str
    extrait: str  # le texte du morceau trouvé
    score: float
    rangs: dict = field(default_factory=dict)  # ex. {"mots_cles": 3, "sens": 1}

    @property
    def nom(self) -> str:
        article = f"Article {self.num}" if self.num else "Article sans numéro"
        return f"{article}{' : ' + self.titre if self.titre else ''}"


COLONNES = """a.id, a.num, coalesce(a.titre, ''), a.texte_titre, coalesce(a.sections, ''),
              a.etendu, a.date_fin, a.url, m.texte"""


def _par_article(lignes: list[tuple], nb: int) -> list[Resultat]:
    """Garde le premier morceau de chaque article (lignes déjà triées), jusqu'à nb articles."""
    vus, resultats = set(), []
    for *infos, score in lignes:
        if infos[0] in vus:
            continue
        vus.add(infos[0])
        resultats.append(Resultat(*infos, score=float(score)))
        if len(resultats) == nb:
            break
    return resultats


def recherche_mots_cles(cur, question: str, nb: int = 5) -> list[Resultat]:
    """
    Les mots de la question sont réduits à leur racine (« démission » -> « demiss »),
    sans accents et sans mots vides (« le », « de »…). Un morceau est trouvé s'il
    contient AU MOINS UN de ces mots ; il est classé plus haut s'il en contient
    plusieurs, souvent et proches les uns des autres.
    """
    cur.execute(
        f"""
        WITH q AS (
            SELECT to_tsquery('simple', string_agg(quote_literal(mot), ' | ')) AS requete
            FROM unnest(tsvector_to_array(to_tsvector('francais', %s))) AS mot
            -- « les » devient « le » et n'est plus retiré : on enlève les racines
            -- qui sont elles-mêmes des mots vides (ts_lexize les renvoie vides)
            WHERE coalesce(array_length(ts_lexize('french_stem', mot), 1), 0) > 0
        )
        SELECT {COLONNES}, ts_rank_cd(m.mots_cles, q.requete, 1) AS score
        FROM morceaux m JOIN articles a ON a.id = m.article_id, q
        WHERE q.requete IS NOT NULL AND m.mots_cles @@ q.requete
          AND a.categorie = ANY(%s)
        ORDER BY score DESC
        LIMIT %s
        """,
        (question, CATEGORIES_CHERCHEES, CANDIDATS),
    )
    return _par_article(cur.fetchall(), nb)


def recherche_sens(cur, question: str, nb: int = 5, vecteur: list[float] | None = None) -> list[Resultat]:
    """Les morceaux dont le vecteur est le plus proche de celui de la question."""
    v = str(vecteur or vecteurs([question])[0])
    # L'index HNSW ne renvoie par défaut que 40 voisins : on en demande assez pour CANDIDATS
    cur.execute(f"SET hnsw.ef_search = {max(100, CANDIDATS)}")
    cur.execute(
        f"""
        SELECT {COLONNES}, 1 - (m.vecteur <=> %s::vector) AS score
        FROM morceaux m JOIN articles a ON a.id = m.article_id
        WHERE a.categorie = ANY(%s)
        ORDER BY m.vecteur <=> %s::vector
        LIMIT %s
        """,
        (v, CATEGORIES_CHERCHEES, v, CANDIDATS),
    )
    return _par_article(cur.fetchall(), nb)


def fusion_rrf(listes: dict[str, list[Resultat]], nb: int, k: int = K_RRF) -> list[Resultat]:
    """
    Reciprocal Rank Fusion : chaque article reçoit 1 / (k + rang) points dans
    chaque liste où il apparaît. Un article bien classé dans les deux listes
    passe devant un article très bien classé dans une seule.
    """
    scores: dict[str, float] = {}
    exemplaire: dict[str, Resultat] = {}
    rangs: dict[str, dict] = {}
    for methode, resultats in listes.items():
        for rang, r in enumerate(resultats, start=1):
            scores[r.article_id] = scores.get(r.article_id, 0.0) + 1 / (k + rang)
            exemplaire.setdefault(r.article_id, r)
            rangs.setdefault(r.article_id, {})[methode] = rang
    ordre = sorted(scores, key=lambda aid: scores[aid], reverse=True)[:nb]
    fusion = []
    for aid in ordre:
        r = exemplaire[aid]
        fusion.append(Resultat(**{**r.__dict__, "score": scores[aid], "rangs": rangs[aid]}))
    return fusion


def rechercher(question: str, type_recherche: str = "hybride", nb: int = 5, cur=None) -> list[Resultat]:
    """Point d'entrée unique : lance la recherche demandée."""
    if type_recherche not in TYPES:
        raise ValueError(f"Type de recherche inconnu : {type_recherche}. Choix : {TYPES}")
    if recherche_memoire.actif():
        # Démo en ligne : pas de base, les données sont dans des fichiers (étape 10)
        return _rechercher(type_recherche, nb,
                           lambda n: recherche_memoire.recherche_mots_cles(question, n),
                           lambda n: recherche_memoire.recherche_sens(question, n))
    fermer = cur is None
    if cur is None:
        cnx = connexion()
        cur = cnx.cursor()
    try:
        return _rechercher(type_recherche, nb,
                           lambda n: recherche_mots_cles(cur, question, n),
                           lambda n: recherche_sens(cur, question, n))
    finally:
        if fermer:
            cnx.close()


def _rechercher(type_recherche: str, nb: int, mots_cles, sens) -> list[Resultat]:
    if type_recherche == "mots_cles":
        return mots_cles(nb)
    if type_recherche == "sens":
        return sens(nb)
    # Hybride : on prend plus de candidats dans chaque liste avant de fusionner
    return fusion_rrf({"mots_cles": mots_cles(20), "sens": sens(20)}, nb)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Chercher dans la convention Syntec")
    parser.add_argument("question")
    parser.add_argument("--type", choices=TYPES, default="hybride")
    parser.add_argument("--nb", type=int, default=5)
    args = parser.parse_args()
    for i, r in enumerate(rechercher(args.question, args.type, args.nb), start=1):
        etendu = {True: "étendu", False: "NON ÉTENDU", None: "extension : à vérifier"}[r.etendu]
        print(f"{i}. {r.nom}  [{etendu}]  score {r.score:.3f} {r.rangs or ''}")
        print(f"   {r.texte_titre}")
        if r.sections:
            print(f"   {r.sections}")
        print(f"   {r.url}")


if __name__ == "__main__":
    main()
