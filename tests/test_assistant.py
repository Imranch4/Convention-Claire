"""
Tests de l'assistant (src/assistant.py) avec un FAUX modèle et une FAUSSE recherche.

On vérifie le chemin dans le graphe (répondre ou refuser), les liens, les
avertissements, et que le modèle ne reçoit jamais la question non masquée.
Ces tests ne demandent ni base, ni Ollama, ni Groq.
"""

import json
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import assistant  # noqa: E402
import llm  # noqa: E402
import recherche  # noqa: E402
import suivi  # noqa: E402
from recherche import Resultat  # noqa: E402

FIN = date(2999, 1, 1)


def resultat(aid, num, titre, etendu=True, date_fin=FIN, extrait="Texte de l'article."):
    return Resultat(article_id=aid, num=num, titre=titre, texte_titre="Convention Syntec", sections="Titre 4",
                    etendu=etendu, date_fin=date_fin, url=f"https://www.legifrance.gouv.fr/conv_coll/id/{aid}",
                    extrait=extrait, score=1.0)


class FauxModele:
    """Répond selon l'étape (reconnue par sa consigne) et garde tout ce qu'il a reçu."""

    def __init__(self, analyse, verification, reponse="Le préavis est de 3 mois [1]."):
        self.analyse, self.verification, self.reponse = analyse, verification, reponse
        self.recus = []

    def __call__(self, systeme, utilisateur, en_json=False):
        self.recus.append(utilisateur)
        if systeme is assistant.CONSIGNE_ANALYSER:
            texte = json.dumps(self.analyse)
        elif systeme is assistant.CONSIGNE_VERIFIER:
            texte = json.dumps(self.verification)
        else:
            texte = self.reponse
        return llm.ReponseLLM(texte, 100, 10, 0.01, "faux", "faux-modele")


@pytest.fixture
def faux(monkeypatch):
    monkeypatch.setattr(suivi, "client", lambda: None)  # pas de Langfuse
    monkeypatch.setattr(llm, "fournisseur_actif", lambda: ("faux", "faux-modele"))
    monkeypatch.setattr(assistant, "date_donnees", lambda: "2026-12-23")
    assistant._graphe = None

    def installer(modele, resultats):
        monkeypatch.setattr(llm, "generer", modele)
        monkeypatch.setattr(recherche, "rechercher", lambda *a, **k: list(resultats))
        return modele
    return installer


def test_reponse_avec_source_et_lien(faux):
    modele = faux(FauxModele({"reformulation": "durée du préavis", "hors_champ": None},
                             {"suffisant": True, "articles": [1]}),
                  [resultat("KALIARTI000047513833", "4.2", "Durée du préavis")])
    r = assistant.demander("Quelle est la durée du préavis d'un cadre ?")
    assert r["refus"] is False
    assert r["sources"][0]["url"] == "https://www.legifrance.gouv.fr/conv_coll/id/KALIARTI000047513833"
    assert r["avertissement_juridique"] == "Cet outil ne remplace pas un conseil juridique."
    assert "DILA" in r["source_donnees"] and "2026-12-23" in r["source_donnees"]
    assert [e["nom"] for e in r["etapes"]] == ["masquer", "analyser", "chercher", "vérifier", "répondre"]
    assert len(modele.recus) == 3


def test_refus_si_textes_insuffisants(faux):
    faux(FauxModele({"reformulation": "x", "hors_champ": None}, {"suffisant": False, "articles": []}),
         [resultat("KALIARTI000000000001", "1", "Autre sujet")])
    r = assistant.demander("Question sans réponse dans la convention ?")
    assert r["refus"] is True and r["motif"] == "insuffisant"
    assert "Je n'ai pas trouvé" in r["reponse"]
    assert r["etapes"][-1]["nom"] == "refuser"


def test_refus_salaires_sans_recherche(faux):
    modele = faux(FauxModele({"reformulation": "salaire minimum", "hors_champ": "salaires"}, {}), [])
    r = assistant.demander("Quel est le salaire minimum d'un cadre position 2.1 ?")
    assert r["refus"] is True and r["motif"] == "salaires"
    assert "chercher" not in [e["nom"] for e in r["etapes"]]
    assert len(modele.recus) == 1  # seulement l'analyse


def test_verification_qui_dit_oui_sans_article_vaut_refus(faux):
    faux(FauxModele({"reformulation": "x", "hors_champ": None}, {"suffisant": True, "articles": []}),
         [resultat("KALIARTI000000000001", "1", "Sujet")])
    assert assistant.demander("Question ?")["refus"] is True


def test_numero_d_article_invente_ignore(faux):
    faux(FauxModele({"reformulation": "x", "hors_champ": None}, {"suffisant": True, "articles": [1, 9]}),
         [resultat("KALIARTI000000000001", "1", "Sujet")])
    r = assistant.demander("Question ?")
    assert [s["n"] for s in r["sources"]] == [1]


def test_avertissements_non_etendu_et_date_de_fin(faux):
    faux(FauxModele({"reformulation": "x", "hors_champ": None}, {"suffisant": True, "articles": [1, 2]},
                    reponse="Règle A [1]. Règle B [2]."),
         [resultat("KALIARTI000000000001", "1", "A", etendu=False),
          resultat("KALIARTI000000000002", "2", "B", etendu=None, date_fin=date(2027, 1, 1))])
    avertissements = " ".join(assistant.demander("Question ?")["avertissements"])
    assert "n'est pas étendu" in avertissements
    assert "cesse de s'appliquer le 01/01/2027" in avertissements
    assert "extension n'est pas précisée" in avertissements


def test_le_modele_ne_recoit_jamais_la_question_non_masquee(faux):
    modele = faux(FauxModele({"reformulation": "préavis", "hors_champ": None}, {"suffisant": True, "articles": [1]}),
                  [resultat("KALIARTI000000000001", "1", "Préavis")])
    r = assistant.demander("M. Dupont (dupont@exemple.fr) démissionne, quel préavis ?")
    tout = " ".join(modele.recus)
    assert "Dupont" not in tout and "dupont@exemple.fr" not in tout
    assert "Dupont" not in r["question_masquee"]


def test_articles_modification_classes_apres(faux):
    modif = resultat("KALIARTI000000000009", "14", "Modification de l'article 4.4 « Indemnité »")
    normal = resultat("KALIARTI000000000001", "4.4", "Indemnité compensatrice de préavis")
    faux(FauxModele({"reformulation": "x", "hors_champ": None}, {"suffisant": True, "articles": [1]}),
         [modif, normal])
    r = assistant.demander("Question ?")
    assert r["articles_trouves"] == ["KALIARTI000000000001", "KALIARTI000000000009"]


def test_lire_json_tolerant():
    assert llm.lire_json('Voici : ```json\n{"a": 1}\n```') == {"a": 1}
    assert llm.lire_json("pas de json") == {}
