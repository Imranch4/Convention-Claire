"""
Premier essai des 3 recherches sur 10 questions (étape 7).

Ce n'est PAS l'évaluation (étape 9) : il n'y a pas encore de réponses attendues
vérifiées. On regarde seulement, à l'œil, si les articles trouvés ont un rapport
avec la question.

Utilisation :
    .venv\\Scripts\\python.exe src\\essai_recherche.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import connexion  # noqa: E402
from recherche import TYPES, rechercher  # noqa: E402

QUESTIONS = [
    "Quelle est la durée du préavis de démission d'un cadre ?",
    "Combien de temps dure la période d'essai d'un ETAM ?",
    "Combien de jours de congé pour le mariage d'un salarié ?",
    "Comment calculer l'indemnité de licenciement d'un ingénieur ?",
    "Le salaire est-il maintenu pendant un arrêt maladie ?",
    "Qui peut être en forfait jours ?",
    "Mon salarié veut travailler depuis chez lui deux jours par semaine, quelles règles ?",
    "Les heures sup sont payées combien ?",
    "Y a-t-il une prime de vacances ?",
    "Quel est le salaire minimum d'un cadre position 2.1 ?",
]


def court(texte: str, n: int) -> str:
    return texte if len(texte) <= n else texte[: n - 1] + "…"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    with connexion() as cnx, cnx.cursor() as cur:
        for numero, question in enumerate(QUESTIONS, start=1):
            print(f"\n### Q{numero}. {question}")
            for type_recherche in TYPES:
                debut = time.time()
                resultats = rechercher(question, type_recherche, nb=3, cur=cur)
                duree = time.time() - debut
                noms = " ; ".join(court(f"{r.nom} ({court(r.texte_titre, 35)})", 90) for r in resultats)
                print(f"- {type_recherche:<9} ({duree:.2f} s) : {noms or '(rien trouvé)'}")


if __name__ == "__main__":
    main()
