"""
Tests de l'interface Gradio (src/interface.py), sans base ni modèle.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import interface  # noqa: E402
import llm  # noqa: E402

REPONSE = {
    "refus": False, "reponse": "Le préavis est de 3 mois [1].",
    "sources": [{"n": 1, "nom": "Article 4.2 : Durée du préavis", "url": "https://www.legifrance.gouv.fr/conv_coll/id/X",
                 "texte": "Convention Syntec", "sections": "Titre 4"}],
    "avertissements": ["L'article [1] cesse de s'appliquer le 01/01/2027."],
    "avertissement_juridique": "Cet outil ne remplace pas un conseil juridique.",
    "source_donnees": "Textes : DILA, base KALI, Licence Ouverte.", "duree_s": 9.1,
    "fournisseur": "groq", "modele": "openai/gpt-oss-120b",
}


def test_reponse_avec_lien_avertissement_et_mention_juridique():
    texte = interface.mettre_en_forme(REPONSE)
    assert "[Article 4.2 : Durée du préavis](https://www.legifrance.gouv.fr/conv_coll/id/X)" in texte
    assert "cesse de s'appliquer" in texte
    assert "Cet outil ne remplace pas un conseil juridique" in texte
    assert "DILA" in texte


def test_refus_montre_articles_proches():
    texte = interface.mettre_en_forme({**REPONSE, "refus": True, "reponse": "Je n'ai pas trouvé."})
    assert "Pas de réponse sûre" in texte and "à vérifier vous-même" in texte


def test_question_trop_courte():
    assert "au moins 3" in interface.repondre("  ", "Par le sens")


def test_limite_groq_message_clair(monkeypatch):
    def limite(q, t):
        raise llm.LimiteAtteinte("limite", 60)
    monkeypatch.setattr(interface.assistant, "demander", limite)
    assert "Réessayez" in interface.repondre("Durée du préavis ?", "Par le sens")


def test_erreur_sans_la_question(monkeypatch):
    def plante(q, t):
        raise RuntimeError(q)
    monkeypatch.setattr(interface.assistant, "demander", plante)
    texte = interface.repondre("M. Dupont démissionne", "Hybride (mots-clés + sens)")
    assert "Dupont" not in texte and "RuntimeError" in texte


def test_presentation_contient_la_mention_juridique():
    assert "Cet outil ne remplace pas un conseil juridique" in interface.PRESENTATION
