"""
Connexion aux modèles d'IA : Ollama (local) ou Groq (en ligne).

Un seul réglage dans .env : LLM_FOURNISSEUR=ollama ou LLM_FOURNISSEUR=groq.
Le reste du code appelle seulement generer(), sans savoir quel modèle répond.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass

import httpx

import config  # noqa: F401  (charge le fichier .env)

URL_GROQ = "https://api.groq.com/openai/v1/chat/completions"
ATTENTE_MAX_S = 90  # au-delà, on n'attend pas : c'est la limite du jour


class LimiteAtteinte(Exception):
    """Groq refuse de répondre pour l'instant (trop de demandes)."""

    def __init__(self, message: str, attente_s: float):
        super().__init__(message)
        self.attente_s = attente_s


@dataclass
class ReponseLLM:
    texte: str
    jetons_entree: int
    jetons_sortie: int
    duree_s: float
    fournisseur: str
    modele: str


def fournisseur_actif() -> tuple[str, str]:
    fournisseur = os.getenv("LLM_FOURNISSEUR", "ollama").strip().lower()
    if fournisseur == "groq":
        return "groq", os.getenv("GROQ_MODELE", "openai/gpt-oss-120b")
    if fournisseur == "ollama":
        return "ollama", os.getenv("OLLAMA_MODELE", "qwen2.5:7b")
    raise SystemExit(f"LLM_FOURNISSEUR inconnu : {fournisseur!r}. Choix : ollama ou groq.")


def _ollama(messages: list[dict], modele: str, en_json: bool) -> tuple[str, int, int]:
    corps = {
        "model": modele,
        "messages": messages,
        "stream": False,
        # num_ctx : taille de la mémoire de lecture. La valeur par défaut d'Ollama
        # peut être trop petite et couper les articles sans prévenir.
        "options": {"temperature": 0, "num_ctx": 8192},
    }
    if en_json:
        corps["format"] = "json"
    r = httpx.post(f"{config.OLLAMA_URL}/api/chat", json=corps, timeout=900)
    r.raise_for_status()
    d = r.json()
    return d["message"]["content"], d.get("prompt_eval_count", 0), d.get("eval_count", 0)


def _groq(messages: list[dict], modele: str, en_json: bool) -> tuple[str, int, int]:
    cle = os.getenv("GROQ_CLE_API", "").strip()
    if not cle:
        raise SystemExit("Il manque GROQ_CLE_API dans le fichier .env (voir docs/08_assistant.md).")
    corps = {"model": modele, "messages": messages, "temperature": 0}
    if en_json:
        corps["response_format"] = {"type": "json_object"}
    for essai in range(3):
        r = httpx.post(URL_GROQ, json=corps, headers={"Authorization": f"Bearer {cle}"}, timeout=120)
        if r.status_code == 429:
            attente = float(r.headers.get("retry-after", 10))
            # Attente longue = limite du jour atteinte : inutile d'attendre des heures
            if attente > ATTENTE_MAX_S or essai == 2:
                raise LimiteAtteinte(f"Limite Groq atteinte (réessayer dans {attente:.0f} s).", attente)
            time.sleep(attente)  # limite par minute : on attend un peu puis on réessaie
            continue
        r.raise_for_status()
        break
    d = r.json()
    usage = d.get("usage", {})
    return d["choices"][0]["message"]["content"], usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)


def generer(systeme: str, utilisateur: str, en_json: bool = False) -> ReponseLLM:
    """Envoie un message au modèle actif et renvoie sa réponse, avec jetons et durée."""
    fournisseur, modele = fournisseur_actif()
    messages = [{"role": "system", "content": systeme}, {"role": "user", "content": utilisateur}]
    debut = time.time()
    appel = _groq if fournisseur == "groq" else _ollama
    texte, entree, sortie = appel(messages, modele, en_json)
    return ReponseLLM(texte.strip(), entree, sortie, time.time() - debut, fournisseur, modele)


def lire_json(texte: str) -> dict:
    """Lit un objet JSON dans la réponse du modèle, même entouré de texte ou de ```."""
    try:
        return json.loads(texte)
    except json.JSONDecodeError:
        trouve = re.search(r"\{.*\}", texte, re.DOTALL)
        if trouve:
            try:
                return json.loads(trouve.group(0))
            except json.JSONDecodeError:
                pass
    return {}
