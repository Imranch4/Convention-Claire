"""Tests du masquage des données personnelles (src/masquage.py)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from masquage import MASQUE, masquer, masquer_pour_langfuse  # noqa: E402


@pytest.mark.parametrize("question, interdit", [
    ("Écrivez à paul.durand@exemple.fr pour le préavis", "paul.durand@exemple.fr"),
    ("Son numéro est le 06 12 34 56 78.", "06 12 34 56 78"),
    ("Appeler le +33 6 12 34 56 78", "+33 6 12 34 56 78"),
    ("Numéro de sécu 1 85 05 78 006 084 36, est-ce utile ?", "1 85 05 78 006 084 36"),
    ("Il habite 12 rue des Lilas à Lyon", "12 rue des Lilas"),
    ("Le matricule 4589123 est en arrêt", "4589123"),
    ("Mme Martin est en congé maternité", "Martin"),
    ("M. Dupont veut démissionner", "Dupont"),
    ("Monsieur Jean Durand est cadre", "Durand"),
    ("Mon salarié Karim est en arrêt maladie", "Karim"),
    ("Est-ce que Julie Bernard a droit à une prime ?", "Bernard"),
    ("Est-ce que Julie Bernard a droit à une prime ?", "Julie"),
    ("IBAN FR76 3000 6000 0112 3456 7890 189", "FR76 3000"),
])
def test_donnees_personnelles_masquees(question, interdit):
    masquee = masquer(question)
    assert interdit not in masquee
    assert MASQUE in masquee


@pytest.mark.parametrize("question", [
    "Quelle est la durée du préavis d'un cadre ?",
    "Combien de jours de congé pour un mariage chez Syntec ?",
    "Un ETAM en CDI a-t-il droit à la prime de vacances ?",
    "Que dit l'article 4.2 de la convention ?",
    "Le salarié peut-il refuser le télétravail le lundi ?",
    "Combien d'heures par semaine pour 35 heures en modalité 1 ?",
])
def test_questions_normales_intactes(question):
    assert masquer(question) == question


def test_limite_connue_prenom_seul_en_debut_de_phrase():
    # Limite documentée : un prénom seul en début de phrase n'est pas repéré.
    # Si ce test échoue un jour, c'est une amélioration : mettre à jour la doc.
    assert masquer("Paul est en arrêt maladie.") == "Paul est en arrêt maladie."


def test_masquage_pour_langfuse_imbrique():
    data = {"question": "M. Dupont démissionne", "liste": ["mail : a@b.fr"], "n": 3}
    masque = masquer_pour_langfuse(data=data)
    assert "Dupont" not in masque["question"]
    assert "a@b.fr" not in masque["liste"][0]
    assert masque["n"] == 3
