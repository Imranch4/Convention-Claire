"""
Prépare le dossier à envoyer sur Hugging Face Spaces (démo en ligne, étape 10).

Le dossier deploiement/space/ (jamais sur GitHub) contient :
- README.md        : la fiche du Space (en-tête lu par Hugging Face : Gradio, Python 3.12) ;
- app.py           : lance l'interface avec les réglages de la démo ;
- requirements.txt : les bibliothèques de la démo (pas de PostgreSQL, pas d'Ollama) ;
- src/             : seulement les fichiers utiles à la démo ;
- donnees/         : les fichiers créés par src/exporter_donnees.py.

Aucun secret n'est copié : la clé Groq se met dans les réglages du Space (« Secrets »).

Utilisation :
    .venv\\Scripts\\python.exe src\\exporter_donnees.py
    .venv\\Scripts\\python.exe deploiement\\preparer_space.py
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SORTIE = RACINE / "deploiement" / "space"
DONNEES = RACINE / "deploiement" / "donnees"

FICHIERS_SRC = ["interface.py", "assistant.py", "llm.py", "recherche.py", "recherche_memoire.py",
                "config.py", "masquage.py", "suivi.py", "vecteurs_sur_place.py"]
FICHIERS_DONNEES = ["morceaux.json", "vecteurs.npy", "info.json"]

# torch : la plus récente des versions listées par la page ZeroGPU (2.8.0 à 2.13.0).
# Le PC a été testé avec torch 2.16 : la version 2.13 sera vérifiée au premier démarrage du Space.
REQUIREMENTS = """\
# Démo en ligne Convention Claire (Hugging Face ZeroGPU). Gradio est installé par Hugging Face.
httpx>=0.27
python-dotenv>=1.0
langgraph>=1.3
langfuse>=5.3
numpy>=2.0
snowballstemmer>=3.0
torch==2.13.0
sentence-transformers>=5.0
"""

README = """\
---
title: Convention Claire
emoji: ⚖️
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: {gradio}
python_version: "3.12"
app_file: app.py
pinned: false
short_description: Trouver la règle de la convention Syntec et l'article exact
---

# Convention Claire (démo)

Aide la personne chargée des RH d'une petite entreprise à trouver la règle de la
convention collective Syntec (IDCC 1486) qui s'applique, avec l'article exact à vérifier.

**Cet outil ne remplace pas un conseil juridique.**

- Textes : DILA, base KALI, Licence Ouverte. Salaires minimaux hors champ dans cette version.
- Modèle de réponse : Groq (offre gratuite, nombre de questions limité par jour).
- Les questions sont masquées (noms, e-mails, téléphones…) avant d'être envoyées au modèle.
"""

APP = '''\
"""Démo en ligne : fichiers en mémoire, vecteurs calculés sur place, réponses par Groq."""
import os
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
os.environ.setdefault("CONVENTION_DONNEES", str(ICI / "donnees"))
os.environ.setdefault("VECTEURS_SUR_PLACE", "1")
os.environ.setdefault("LLM_FOURNISSEUR", "groq")
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
sys.path.insert(0, str(ICI / "src"))

import vecteurs_sur_place  # noqa: E402,F401  (charge le modèle au démarrage, comme le demande ZeroGPU)
from interface import construire  # noqa: E402

demo = construire()

if __name__ == "__main__":
    demo.queue(default_concurrency_limit=2).launch(run_history=False)
'''


def preparer() -> None:
    manquants = [f for f in FICHIERS_DONNEES if not (DONNEES / f).exists()]
    if manquants:
        raise SystemExit(f"Données manquantes {manquants} : lance d'abord src/exporter_donnees.py")
    import gradio

    if SORTIE.exists():
        shutil.rmtree(SORTIE)
    (SORTIE / "src").mkdir(parents=True)
    (SORTIE / "donnees").mkdir()
    for f in FICHIERS_SRC:
        shutil.copy2(RACINE / "src" / f, SORTIE / "src" / f)
    for f in FICHIERS_DONNEES:
        shutil.copy2(DONNEES / f, SORTIE / "donnees" / f)
    (SORTIE / "requirements.txt").write_text(REQUIREMENTS, encoding="utf-8")
    (SORTIE / "README.md").write_text(README.format(gradio=gradio.__version__), encoding="utf-8")
    (SORTIE / "app.py").write_text(APP, encoding="utf-8")

    # Contrôle : aucun fichier de secrets, rien de trop gros (Hugging Face demande Git LFS au-delà de 10 Mo)
    for chemin in SORTIE.rglob("*"):
        if chemin.is_file():
            if chemin.name.startswith(".env"):
                raise SystemExit(f"Fichier de secrets copié par erreur : {chemin}")
            if chemin.stat().st_size > 10 * 1024 * 1024:
                raise SystemExit(f"Fichier trop gros pour un envoi simple : {chemin}")
    taille = sum(c.stat().st_size for c in SORTIE.rglob("*") if c.is_file()) / 1e6
    print(f"Dossier prêt : {SORTIE} ({taille:.1f} Mo)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    preparer()
