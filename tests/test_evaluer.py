"""
Tests de l'évaluation (src/evaluer.py), du fichier de questions et de la limite Groq.
Sans base, sans modèle.
"""

import json
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import evaluer  # noqa: E402
import llm  # noqa: E402


def test_rang():
    assert evaluer.rang(["A", "B", "C"], {"C"}) == 3
    assert evaluer.rang(["A", "B"], {"B", "A"}) == 1
    assert evaluer.rang(["A"], {"Z"}) is None


def test_element_present_sans_souci_des_espaces_ni_majuscules():
    assert evaluer.contient_element("Le préavis est de 3\u00a0mois.", ["3 mois"])
    assert evaluer.contient_element("TROIS MOIS de préavis", ["3 mois", "trois mois"])
    assert not evaluer.contient_element("Le préavis est de 2 mois.", ["3 mois"])


def test_questions_cochees(tmp_path, monkeypatch):
    page = tmp_path / "verification.md"
    page.write_text("- [x] Q01 vérifiée\n- [ ] Q02 vérifiée\n- [X] Q03 vérifiée\n", encoding="utf-8")
    monkeypatch.setattr(evaluer, "VERIFICATION", page)
    assert evaluer.questions_verifiees() == {"Q01", "Q03"}


QUESTION = {"id": "Q01", "attendu": "reponse", "articles": ["A1"], "aussi_acceptes": ["A2"],
            "elements": ["3 mois"]}


def reponse(refus=False, cites=(), trouves=(), texte="", motif=None):
    return {"refus": refus, "motif": motif, "articles_cites": list(cites),
            "articles_trouves": list(trouves), "reponse": texte}


def test_juste_si_bon_article_cite_et_element_present():
    j = evaluer.juger(QUESTION, reponse(cites=["A2"], trouves=["X", "A2"], texte="3 mois [1]"))
    assert j["juste"] and j["rang_article_trouve"] == 2 and not j["cite_un_autre_article"]


def test_pas_juste_si_mauvais_article_cite():
    j = evaluer.juger(QUESTION, reponse(cites=["X"], trouves=["X"], texte="3 mois [1]"))
    assert not j["juste"] and j["cite_un_autre_article"]


def test_refus_a_tort():
    j = evaluer.juger(QUESTION, reponse(refus=True, motif="insuffisant", texte="3 mois"))
    assert j["refus_a_tort"] and not j["juste"] and not j["element_present"]


def test_bon_refus_et_motif():
    q = {"id": "Q46", "attendu": "refus", "motif_attendu": "salaires"}
    assert evaluer.juger(q, reponse(refus=True, motif="salaires"))["bon_motif"]
    j = evaluer.juger(q, reponse(refus=True, motif="insuffisant"))
    assert j["bon_refus"] and not j["bon_motif"]
    assert not evaluer.juger(q, reponse(refus=False))["bon_refus"]


def test_fichier_de_questions():
    """60 questions, 15 sans réponse, identifiants uniques, champs remplis."""
    questions = json.loads((evaluer.QUESTIONS).read_text(encoding="utf-8"))
    assert len(questions) == 60
    assert len({q["id"] for q in questions}) == 60
    assert sum(q["attendu"] == "refus" for q in questions) == 15
    for q in questions:
        if q["attendu"] == "reponse":
            assert q["articles"] and q["extrait"] and q["elements"], q["id"]
        else:
            assert q["motif_attendu"] in {"insuffisant", "salaires", "sans_rapport"}, q["id"]


class FausseReponse:
    def __init__(self, statut, entetes=None):
        self.status_code, self.headers = statut, entetes or {}


def test_limite_du_jour_groq_arrete_sans_attendre(monkeypatch):
    monkeypatch.setenv("GROQ_CLE_API", "fausse")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: FausseReponse(429, {"retry-after": "3600"}))
    monkeypatch.setattr(llm.time, "sleep", lambda s: pytest.fail("ne doit pas attendre une heure"))
    with pytest.raises(llm.LimiteAtteinte) as erreur:
        llm._groq([], "modele", False)
    assert erreur.value.attente_s == 3600


# ------------------------------------------------------------------
# L'attente quand le quota est vide
# ------------------------------------------------------------------

def suite(*evenements):
    """Un faux assistant qui lève ou renvoie les événements, dans l'ordre."""
    reste = list(evenements)

    def demander(question, type_recherche):
        e = reste.pop(0)
        if isinstance(e, Exception):
            raise e
        return e
    return demander


def test_attend_le_quota_puis_recommence():
    pauses = []
    demander = suite(llm.LimiteAtteinte("jour", 800), llm.LimiteAtteinte("minute", 20), {"reponse": "ok"})
    assert evaluer.demander_avec_attente(demander, "q", True, pauses.append) == ({"reponse": "ok"}, 0)
    assert pauses == [evaluer.ATTENTE_JOUR_S, evaluer.ATTENTE_MINUTE_S]


def test_sans_l_option_la_limite_arrete_le_programme():
    with pytest.raises(llm.LimiteAtteinte):
        evaluer.demander_avec_attente(suite(llm.LimiteAtteinte("jour", 800)), "q", False, pytest.fail)


def test_une_panne_du_reseau_est_comptee_puis_abandonnee():
    demander = suite(httpx.ConnectError("coupé"), {"reponse": "ok"})
    assert evaluer.demander_avec_attente(demander, "q", True, lambda s: None) == ({"reponse": "ok"}, 1)
    with pytest.raises(httpx.ConnectError):
        evaluer.demander_avec_attente(suite(*[httpx.ConnectError("coupé")] * 9), "q", True, lambda s: None)


def test_une_cle_refusee_n_est_pas_reessayee():
    refus = httpx.HTTPStatusError("clé", request=httpx.Request("POST", "http://x"), response=httpx.Response(401))
    with pytest.raises(httpx.HTTPStatusError):
        evaluer.demander_avec_attente(suite(refus), "q", True, pytest.fail)
