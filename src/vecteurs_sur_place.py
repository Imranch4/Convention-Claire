"""
Le modèle bge-m3 directement dans l'application (démo en ligne, sans Ollama).

Sur Hugging Face ZeroGPU, une carte graphique n'est prêtée que pendant les fonctions
marquées @spaces.GPU ; la documentation demande de placer le modèle sur « cuda » dès le
chargement du module. Sur un PC sans la bibliothèque `spaces`, tout tourne sur le processeur.

Les morceaux ont été transformés en vecteurs par Ollama (même modèle bge-m3) : la
comparaison des deux est vérifiée par tests/test_recherche_memoire.py et notée dans
docs/10_interface.md.
"""

from __future__ import annotations

from sentence_transformers import SentenceTransformer

NOM_MODELE = "BAAI/bge-m3"

try:
    import spaces  # présent seulement sur Hugging Face

    _sur_zerogpu = True
except ImportError:
    _sur_zerogpu = False

_modele = SentenceTransformer(NOM_MODELE, device="cuda" if _sur_zerogpu else "cpu")


def _calculer(textes: list[str]) -> list[list[float]]:
    return _modele.encode(textes, normalize_embeddings=True).tolist()


# Une question prend moins d'une seconde sur carte graphique : on réserve 20 s au plus,
# pour ne pas consommer le quota journalier des visiteurs plus que nécessaire.
vecteurs = spaces.GPU(duration=20)(_calculer) if _sur_zerogpu else _calculer
