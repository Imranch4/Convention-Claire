"""
Réglages communs : lecture du fichier .env et connexion à la base.
Aucune valeur secrète n'est écrite ici : tout vient du fichier .env.
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
load_dotenv(RACINE / ".env")

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODELE_VECTEURS = os.getenv("MODELE_VECTEURS", "bge-m3")


def connexion():
    """Ouvre une connexion à PostgreSQL avec les réglages du fichier .env."""
    import psycopg

    mot_de_passe = os.getenv("POSTGRES_PASSWORD", "")
    if mot_de_passe in ("", "a_remplir"):
        raise SystemExit("Mets ton propre mot de passe dans POSTGRES_PASSWORD (fichier .env).")
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=mot_de_passe,
    )


def vecteurs(textes: list[str]) -> list[list[float]]:
    """
    Transforme des textes en vecteurs avec le modèle bge-m3 : par Ollama en local, ou
    directement dans l'application si VECTEURS_SUR_PLACE=1 (démo en ligne, sans Ollama).
    """
    if os.getenv("VECTEURS_SUR_PLACE") == "1":
        import vecteurs_sur_place

        return vecteurs_sur_place.vecteurs(textes)
    reponse = httpx.post(f"{OLLAMA_URL}/api/embed",
                         json={"model": MODELE_VECTEURS, "input": textes}, timeout=600)
    reponse.raise_for_status()
    return reponse.json()["embeddings"]
