"""
Tests de la recherche sans base (src/recherche_memoire.py), utilisée par la démo en ligne.

Les tests sur de petites données inventées tournent partout (GitHub Actions compris).
La comparaison avec PostgreSQL est sautée si la base ne répond pas ; celle des vecteurs
est sautée si sentence-transformers ou Ollama manquent.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

import recherche  # noqa: E402
import recherche_memoire as rm  # noqa: E402

VIDES = frozenset({"le", "la", "de", "du", "un", "une", "il", "on", "a", "et", "quel", "est"})


def test_mots_question_sans_accents_racine_et_mots_vides():
    assert rm.mots_question("Quel est le préavis de démission ?", VIDES) == ["preav", "demiss"]


def test_mots_compose_donne_le_mot_entier_et_ses_parties():
    mots = rm.mots_question("Un salarié peut-il partir ?", VIDES)
    assert "peut-il" in mots and "peut" in mots and "il" not in mots


def test_nombres_gardes_tels_quels_et_oe():
    mots = rm.mots_question("Le 13e mois, l'article 4.2 et la main-d'œuvre", VIDES)
    assert "13e" in mots and "4.2" in mots and "oeuvr" in mots


def test_exception_de_racine_postgresql():
    assert rm.mots_question("son époux", VIDES, {"epoux": "epoux"}) == ["son", "epoux"]


@pytest.fixture
def petites_donnees(tmp_path, monkeypatch):
    """3 morceaux de 2 articles ; vecteurs de dimension 2."""
    def morceau(mid, aid, texte, mots):
        return {"id": mid, "article_id": aid, "num": aid[-1], "titre": "", "texte_titre": "Convention",
                "sections": "", "etendu": True, "date_fin": "2999-01-01", "url": f"https://x/{aid}",
                "texte": texte, "mots": mots}
    morceaux = [morceau(1, "ART1", "préavis de démission", {"preav": 1, "demiss": 1}),
                morceau(2, "ART1", "suite du préavis", {"preav": 1, "suit": 1}),
                morceau(3, "ART2", "congés payés et préavis", {"conges": 1, "pai": 1, "preav": 1})]
    (tmp_path / "morceaux.json").write_text(json.dumps(morceaux), encoding="utf-8")
    np.save(tmp_path / "vecteurs.npy", np.array([[1, 0], [0.8, 0.6], [0, 1]], dtype=np.float32))
    (tmp_path / "info.json").write_text(json.dumps({"date_donnees": "2026-12-23", "mots_vides": sorted(VIDES)}),
                                        encoding="utf-8")
    monkeypatch.setenv("CONVENTION_DONNEES", str(tmp_path))
    rm.donnees.cache_clear()
    yield
    rm.donnees.cache_clear()


def test_mots_cles_classe_et_regroupe_par_article(petites_donnees):
    resultats = rm.recherche_mots_cles("préavis de démission", nb=5)
    assert [r.article_id for r in resultats] == ["ART1", "ART2"]  # ART1 une seule fois
    assert resultats[0].extrait == "préavis de démission"
    assert resultats[0].date_fin.year == 2999


def test_mots_cles_rien_trouve(petites_donnees):
    assert rm.recherche_mots_cles("voiture de fonction", nb=5) == []


def test_sens_avec_vecteur_donne(petites_donnees):
    resultats = rm.recherche_sens("question", nb=5, vecteur=[0, 2])
    assert [r.article_id for r in resultats] == ["ART2", "ART1"]
    assert resultats[0].score == pytest.approx(1.0)


def test_rechercher_utilise_les_fichiers_et_la_date(petites_donnees, monkeypatch):
    monkeypatch.setattr("config.vecteurs", lambda textes: [[1.0, 0.0]])
    resultats = recherche.rechercher("préavis de démission", "hybride", nb=2)
    assert resultats[0].article_id == "ART1"  # 1er dans les deux listes
    assert rm.date_donnees() == "2026-12-23"


# ------------------------------------------------------------------
# Comparaisons avec la vraie base (sautées sans PostgreSQL)
# ------------------------------------------------------------------

DOSSIER_EXPORT = RACINE / "deploiement" / "donnees"


def _connexion_ou_saut():
    if not (DOSSIER_EXPORT / "info.json").exists():
        pytest.skip("données non exportées (src/exporter_donnees.py)")
    try:
        from config import connexion

        cnx = connexion()
        cnx.execute("SELECT 1")
        return cnx
    except BaseException as erreur:  # SystemExit si le .env manque
        pytest.skip(f"PostgreSQL ne répond pas : {type(erreur).__name__}")


def test_memes_mots_que_postgresql_sur_les_60_questions(monkeypatch):
    cnx = _connexion_ou_saut()
    monkeypatch.setenv("CONVENTION_DONNEES", str(DOSSIER_EXPORT))
    rm.donnees.cache_clear()
    d = rm.donnees()
    questions = [q["question"] for q in json.loads((RACINE / "evaluation" / "questions.json").read_text(encoding="utf-8"))]
    sql = """SELECT coalesce(array_agg(mot), '{}') FROM unnest(tsvector_to_array(to_tsvector('francais', %s))) AS mot
             WHERE coalesce(array_length(ts_lexize('french_stem', mot), 1), 0) > 0"""
    with cnx:
        for q in questions:
            assert set(cnx.execute(sql, (q,)).fetchone()[0]) == set(rm.mots_question(q, d.mots_vides, d.racines_pg)), q
    rm.donnees.cache_clear()


def test_vecteurs_sur_place_proches_de_ceux_d_ollama():
    pytest.importorskip("sentence_transformers")
    import httpx

    import config

    textes = ["Quelle est la durée du préavis de démission d'un cadre ?", "fausse couche"]
    try:
        ollama = np.array(config.vecteurs(textes))
    except httpx.HTTPError:
        pytest.skip("Ollama ne répond pas")
    import vecteurs_sur_place

    local = np.array(vecteurs_sur_place.vecteurs(textes))
    ollama /= np.linalg.norm(ollama, axis=1, keepdims=True)
    assert (ollama * local).sum(axis=1).min() > 0.99
