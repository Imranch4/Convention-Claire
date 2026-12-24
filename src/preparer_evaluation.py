"""
Prépare les 60 questions de l'évaluation (étape 9).

1. Vérifie le fichier evaluation/questions.json : 60 questions, 15 sans réponse,
   identifiants uniques, champs présents.
2. Pour chaque question avec réponse, vérifie que l'extrait figure MOT POUR MOT
   dans l'article attendu (sinon : arrêt avec erreur).
3. Cherche les autres articles en vigueur qui contiennent le même extrait
   (par exemple un avenant qui recopie la règle) : ils seront aussi acceptés.
   Ils sont écrits dans le champ "aussi_acceptes".
4. Écrit evaluation/verification.md : la page que l'utilisateur relit et coche.

Utilisation :
    .venv\\Scripts\\python.exe src\\preparer_evaluation.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import connexion  # noqa: E402
from recherche import CATEGORIES_CHERCHEES  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
FICHIER = RACINE / "evaluation" / "questions.json"
PAGE = RACINE / "evaluation" / "verification.md"
NB_QUESTIONS = 60
NB_SANS_REPONSE = 15
MOTIFS = {"insuffisant", "salaires", "sans_rapport"}


def normaliser(texte: str) -> str:
    """Pour comparer deux textes sans se soucier des espaces et des apostrophes."""
    texte = texte.replace("’", "'").replace("\u00a0", " ").replace("\u202f", " ")
    return re.sub(r"\s+", " ", texte).strip().lower()


def verifier_structure(questions: list[dict]) -> None:
    ids = [q["id"] for q in questions]
    erreurs = []
    if len(questions) != NB_QUESTIONS:
        erreurs.append(f"{len(questions)} questions au lieu de {NB_QUESTIONS}")
    if len(set(ids)) != len(ids):
        erreurs.append("identifiants en double")
    refus = [q for q in questions if q["attendu"] == "refus"]
    if len(refus) != NB_SANS_REPONSE:
        erreurs.append(f"{len(refus)} questions sans réponse au lieu de {NB_SANS_REPONSE}")
    for q in questions:
        if q["attendu"] == "reponse":
            for champ in ("articles", "extrait", "elements", "reponse_attendue"):
                if not q.get(champ):
                    erreurs.append(f"{q['id']} : champ {champ} vide")
        elif q["attendu"] == "refus":
            if q.get("motif_attendu") not in MOTIFS:
                erreurs.append(f"{q['id']} : motif_attendu doit être {sorted(MOTIFS)}")
        else:
            erreurs.append(f"{q['id']} : attendu doit être 'reponse' ou 'refus'")
    if erreurs:
        raise SystemExit("Fichier de questions invalide :\n- " + "\n- ".join(erreurs))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    questions = json.loads(FICHIER.read_text(encoding="utf-8"))
    verifier_structure(questions)

    with connexion() as cnx, cnx.cursor() as cur:
        cur.execute("""SELECT id, num, titre, texte_titre, url, contenu FROM articles
                       WHERE categorie = ANY(%s)""", (CATEGORIES_CHERCHEES,))
        articles = {r[0]: {"num": r[1], "titre": r[2], "texte": r[3], "url": r[4],
                           "contenu": normaliser(r[5])} for r in cur.fetchall()}

    erreurs = []
    for q in questions:
        if q["attendu"] != "reponse":
            continue
        extrait = normaliser(q["extrait"])
        for art in q["articles"]:
            if art not in articles:
                erreurs.append(f"{q['id']} : article {art} absent des articles cherchés")
        if q["articles"][0] in articles and extrait not in articles[q["articles"][0]]["contenu"]:
            erreurs.append(f"{q['id']} : l'extrait n'est pas dans l'article {q['articles'][0]}")
        q["aussi_acceptes"] = sorted(i for i, a in articles.items()
                                     if extrait in a["contenu"] and i not in q["articles"])
    if erreurs:
        raise SystemExit("Erreurs :\n- " + "\n- ".join(erreurs))

    FICHIER.write_text(json.dumps(questions, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ecrire_page(questions, articles)

    avec = sum(q["attendu"] == "reponse" for q in questions)
    alternatifs = sum(len(q.get("aussi_acceptes", [])) for q in questions)
    print(f"OK : {len(questions)} questions ({avec} avec réponse, {len(questions) - avec} sans).")
    print(f"Tous les extraits ont été retrouvés mot pour mot. Articles aussi acceptés : {alternatifs}.")
    print(f"Page à vérifier : {PAGE.relative_to(RACINE)}")


def nom_article(a: dict) -> str:
    return f"Article {a['num']}" + (f" : {a['titre']}" if a["titre"] else "") if a["num"] else (a["titre"] or "Article sans numéro")


def ecrire_page(questions: list[dict], articles: dict) -> None:
    if PAGE.exists() and "- [x]" in PAGE.read_text(encoding="utf-8").lower() and "--forcer" not in sys.argv:
        print(f"{PAGE.name} contient déjà des cases cochées : page NON réécrite "
              "(ajoute --forcer pour la refaire, les coches seront perdues).")
        return
    lignes = [
        "# Vérification des 60 questions de l'évaluation",
        "",
        "Pour chaque question : ouvre le lien Légifrance, vérifie que l'extrait et la réponse",
        "attendue sont justes, puis coche la case en remplaçant `[ ]` par `[x]`.",
        "Si quelque chose est faux, ne coche pas et écris ta remarque sous la question.",
        "",
        "> Cette page est créée par `src/preparer_evaluation.py`. Les cases cochées sont relues",
        "> par le script d'évaluation : seules les questions cochées comptent.",
        "",
        "## A. Les 45 questions qui ont une réponse dans la convention",
        "",
    ]
    for q in questions:
        if q["attendu"] != "reponse":
            continue
        a = articles[q["articles"][0]]
        lignes += [
            f"### {q['id']}. {q['question']}",
            "",
            f"- **Réponse attendue :** {q['reponse_attendue']}",
            f"- **Article :** [{nom_article(a)}]({a['url']}) — {a['texte'][:110]}",
            f"- **Extrait :** « {q['extrait']} »",
        ]
        autres = q["articles"][1:] + q.get("aussi_acceptes", [])
        if autres:
            lignes.append("- **Aussi acceptés :** " + " ; ".join(
                f"[{nom_article(articles[i])}]({articles[i]['url']})" for i in autres))
        lignes += [f"- [ ] {q['id']} vérifiée", ""]

    lignes += [
        "## B. Les 15 questions sans réponse dans la convention",
        "",
        "L'outil doit **refuser** de répondre. Vérifie qu'il est juste de dire que la",
        "convention Syntec ne répond pas (ou que la question est hors champ).",
        "",
    ]
    noms_motifs = {"insuffisant": "pas dans la convention", "salaires": "hors champ : salaires minimaux",
                   "sans_rapport": "sans rapport avec le travail"}
    for q in questions:
        if q["attendu"] == "refus":
            lignes += [
                f"### {q['id']}. {q['question']}",
                "",
                f"- **Refus attendu ({noms_motifs[q['motif_attendu']]}) :** {q['reponse_attendue']}",
                f"- [ ] {q['id']} vérifiée",
                "",
            ]
    PAGE.write_text("\n".join(lignes), encoding="utf-8")


if __name__ == "__main__":
    main()
