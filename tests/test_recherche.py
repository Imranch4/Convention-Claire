"""
Tests de la recherche (src/recherche.py).

La fusion RRF est testée sans base. Les tests sur la vraie base sont sautés si
PostgreSQL ou Ollama ne répondent pas (par exemple sur GitHub Actions).
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from recherche import Resultat, fusion_rrf  # noqa: E402


def res(aid: str) -> Resultat:
    return Resultat(article_id=aid, num="1", titre="", texte_titre="T", sections="",
                    etendu=True, date_fin=None, url="", extrait="", score=0.0)


def test_rrf_article_present_dans_les_deux_listes_passe_devant():
    listes = {"mots_cles": [res("A"), res("B"), res("C")],
              "sens": [res("D"), res("B"), res("E")]}
    fusion = fusion_rrf(listes, nb=5)
    assert fusion[0].article_id == "B"  # 2e dans les deux listes
    assert fusion[0].rangs == {"mots_cles": 2, "sens": 2}


def test_rrf_score_exact():
    fusion = fusion_rrf({"mots_cles": [res("A")], "sens": [res("A")]}, nb=1, k=60)
    assert fusion[0].score == pytest.approx(2 / 61)


def test_rrf_sans_doublon_et_limite():
    listes = {"mots_cles": [res("A"), res("B")], "sens": [res("B"), res("A")]}
    fusion = fusion_rrf(listes, nb=1)
    assert len(fusion) == 1


def test_rrf_listes_vides():
    assert fusion_rrf({"mots_cles": [], "sens": []}, nb=5) == []


def _base_disponible() -> bool:
    try:
        from config import connexion, vecteurs
        with connexion() as cnx:
            cnx.execute("SELECT 1 FROM morceaux LIMIT 1")
        vecteurs(["test"])
        return True
    except BaseException:  # SystemExit compris (pas de .env)
        return False


@pytest.mark.skipif(not _base_disponible(), reason="base ou Ollama indisponible")
@pytest.mark.parametrize("type_recherche", ["mots_cles", "sens", "hybride"])
def test_vraie_base_trouve_le_preavis(type_recherche):
    from recherche import rechercher
    resultats = rechercher("durée du préavis de démission", type_recherche, nb=5)
    assert len(resultats) == 5
    assert len({r.article_id for r in resultats}) == 5  # un article une seule fois
    assert any("préavis" in (r.titre + r.extrait).lower() for r in resultats)


@pytest.mark.skipif(not _base_disponible(), reason="base ou Ollama indisponible")
def test_vraie_base_question_sans_mot_utile():
    from recherche import rechercher
    # Que des mots vides : la recherche par mots-clés ne trouve rien, sans planter
    assert rechercher("le la les de des", "mots_cles") == []
