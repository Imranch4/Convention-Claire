"""
Suivi de l'assistant avec Langfuse (besoins P2 et E3).

- Si les clés Langfuse ne sont pas dans .env, le suivi est simplement désactivé.
- Tout ce qui part vers Langfuse passe d'abord par masquage.masquer_pour_langfuse.
- On envoie : la question MASQUÉE, les étapes, les durées, les jetons. Jamais
  la question d'origine.
"""

from __future__ import annotations

import os
from contextlib import contextmanager, nullcontext

import config  # noqa: F401  (charge le fichier .env)
from masquage import masquer_pour_langfuse

_client = None


def _cles_presentes() -> bool:
    valeurs = [os.getenv("LANGFUSE_PUBLIC_KEY", ""), os.getenv("LANGFUSE_SECRET_KEY", "")]
    return all(v.strip() and v.strip() != "a_remplir" for v in valeurs)


def client():
    """Le client Langfuse, ou None si le suivi est désactivé."""
    global _client
    if _client is None and _cles_presentes():
        from langfuse import Langfuse
        _client = Langfuse(
            public_key=os.getenv("LANGFUSE_PUBLIC_KEY"),
            secret_key=os.getenv("LANGFUSE_SECRET_KEY"),
            base_url=os.getenv("LANGFUSE_BASE_URL", "https://cloud.langfuse.com"),
            mask=masquer_pour_langfuse,
        )
    return _client


def actif() -> bool:
    return client() is not None


class _Rien:
    """Remplace une observation Langfuse quand le suivi est désactivé."""
    def update(self, **_):
        pass


@contextmanager
def observation(nom: str, type_obs: str = "span", **champs):
    """
    Enregistre une étape dans Langfuse (ou ne fait rien si le suivi est désactivé).
    type_obs : "span" (étape), "generation" (appel au modèle), "retriever" (recherche).
    """
    c = client()
    if c is None:
        with nullcontext():
            yield _Rien()
        return
    with c.start_as_current_observation(name=nom, as_type=type_obs, **champs) as obs:
        yield obs


def envoyer():
    """Envoie à Langfuse ce qui est en attente (à appeler en fin de programme)."""
    c = client()
    if c is not None:
        c.flush()
