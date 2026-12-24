"""Tests de l'API (src/api.py), avec un faux assistant : ni base ni modèle nécessaires."""

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import api  # noqa: E402


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(api.assistant, "date_donnees", lambda: "2026-12-23")
    monkeypatch.setattr(api.llm, "fournisseur_actif", lambda: ("faux", "faux-modele"))
    monkeypatch.setattr(api.assistant, "demander",
                        lambda q, t: {"reponse": "Réponse [1].", "refus": False, "type_recherche": t})
    return TestClient(api.app)


def test_sante(client):
    r = client.get("/sante")
    assert r.status_code == 200
    assert r.json()["date_donnees"] == "2026-12-23"
    assert "conseil juridique" in r.json()["avertissement_juridique"]


def test_question(client):
    r = client.post("/question", json={"question": "Durée du préavis ?", "type_recherche": "sens"})
    assert r.status_code == 200
    assert r.json()["type_recherche"] == "sens"


def test_question_trop_courte_refusee(client):
    assert client.post("/question", json={"question": "a"}).status_code == 422


def test_type_de_recherche_inconnu_refuse(client):
    assert client.post("/question", json={"question": "Durée ?", "type_recherche": "magie"}).status_code == 422


def test_erreur_sans_la_question_dans_le_message(client, monkeypatch):
    def plante(q, t):
        raise RuntimeError(q)
    monkeypatch.setattr(api.assistant, "demander", plante)
    r = client.post("/question", json={"question": "M. Dupont démissionne"})
    assert r.status_code == 500 and "Dupont" not in r.text


def test_limite_groq_renvoie_429(client, monkeypatch):
    def limite(q, t):
        raise api.llm.LimiteAtteinte("limite", 120)
    monkeypatch.setattr(api.assistant, "demander", limite)
    r = client.post("/question", json={"question": "Durée du préavis ?"})
    assert r.status_code == 429 and r.headers["retry-after"] == "120"
