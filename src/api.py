"""
L'API de Convention Claire (besoin I2), avec FastAPI.

Lancer (depuis le dossier du projet) :
    .venv\\Scripts\\python.exe -m uvicorn api:app --app-dir src --port 8000

Puis ouvrir http://127.0.0.1:8000/docs : FastAPI y affiche une page pour essayer l'API.

Adresses :
    GET  /sante     : l'API répond-elle ? quelle date de données ? quel modèle ?
    POST /question  : {"question": "...", "type_recherche": "hybride"} -> réponse + sources

Vie privée : la question n'est ni enregistrée, ni écrite dans les journaux.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assistant  # noqa: E402
import llm  # noqa: E402

app = FastAPI(
    title="Convention Claire",
    description="Trouver la règle de la convention collective Syntec (IDCC 1486), avec l'article exact. "
                + assistant.AVERTISSEMENT,
    version="1.0.0",
)


class Question(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000,
                          examples=["Quelle est la durée du préavis de démission d'un cadre ?"])
    type_recherche: Literal["mots_cles", "sens", "hybride"] = "hybride"


@app.get("/sante")
def sante() -> dict:
    fournisseur, modele = llm.fournisseur_actif()
    return {"etat": "ok", "date_donnees": assistant.date_donnees(), "fournisseur": fournisseur,
            "modele": modele, "avertissement_juridique": assistant.AVERTISSEMENT}


@app.post("/question")
def poser_question(q: Question) -> dict:
    try:
        return assistant.demander(q.question, q.type_recherche)
    except SystemExit as erreur:  # réglage manquant dans .env
        raise HTTPException(status_code=503, detail=str(erreur)) from None
    except llm.LimiteAtteinte as erreur:  # offre gratuite de Groq épuisée pour l'instant
        raise HTTPException(status_code=429, detail="Trop de questions en ce moment, réessayez plus tard.",
                            headers={"Retry-After": str(int(erreur.attente_s))}) from None
    except Exception as erreur:
        # On ne renvoie pas la question dans le message d'erreur
        raise HTTPException(status_code=500, detail=f"Erreur interne : {type(erreur).__name__}") from None
