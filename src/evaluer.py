"""
Évaluation de Convention Claire (étape 9).

Trois parties :

  recherche  : pour les 45 questions qui ont une réponse, les 3 recherches (mots-clés,
               sens, hybride) trouvent-elles le bon article parmi les 5 premiers ?
               Aucun modèle d'IA : quelques minutes.

  assistant  : l'assistant complet, question par question, avec le modèle choisi
               (--fournisseur ollama ou groq). Les résultats sont écrits après CHAQUE
               question : si on arrête (ou si Groq atteint sa limite du jour), on relance
               la même commande et elle reprend où elle s'était arrêtée. Avec --attendre,
               le programme patiente tout seul quand la limite du jour est atteinte.
               Si CONVENTION_DONNEES est réglé, c'est la recherche de la démo en ligne qui
               est testée (sans base), et les résultats vont dans un autre fichier.

  rapport    : rassemble les résultats dans evaluation/resultats/rapport.md.

Seules les questions cochées dans evaluation/verification.md sont évaluées
(option --non-verifiees pour un essai avant la vérification).

Utilisation :
    .venv\\Scripts\\python.exe src\\evaluer.py recherche
    .venv\\Scripts\\python.exe src\\evaluer.py assistant --fournisseur ollama
    .venv\\Scripts\\python.exe src\\evaluer.py assistant --fournisseur groq --attendre
    .venv\\Scripts\\python.exe src\\evaluer.py rapport
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "evaluation"
QUESTIONS = DOSSIER / "questions.json"
VERIFICATION = DOSSIER / "verification.md"
RESULTATS = DOSSIER / "resultats"
NB_TOP = 5            # le bon article doit être dans les 5 premiers résultats
PAUSE_GROQ_S = 40     # pause entre deux questions : limite Groq de 8 000 jetons par minute
ATTENTE_JOUR_S = 45 * 60    # limite du jour : Groq rend une demande toutes les 864 s, une question en utilise 3
ATTENTE_MINUTE_S = 2 * 60   # limite par minute, ou panne passagère du réseau
PANNES_MAX = 5              # au-delà, ce n'est plus une panne passagère : le programme s'arrête


# ------------------------------------------------------------------
# Les questions
# ------------------------------------------------------------------

def questions_verifiees() -> set[str]:
    """Les identifiants cochés « [x] Qnn vérifiée » dans verification.md."""
    if not VERIFICATION.exists():
        return set()
    texte = VERIFICATION.read_text(encoding="utf-8")
    return set(re.findall(r"^- \[[xX]\] (Q\d+) vérifiée", texte, re.MULTILINE))


def charger_questions(non_verifiees: bool) -> list[dict]:
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    if non_verifiees:
        print("⚠️ Essai sur des questions PAS encore vérifiées : résultats non officiels.")
        return questions
    cochees = questions_verifiees()
    gardees = [q for q in questions if q["id"] in cochees]
    if not gardees:
        raise SystemExit("Aucune question cochée dans evaluation/verification.md "
                         "(ou utiliser --non-verifiees pour un essai).")
    if len(gardees) < len(questions):
        print(f"⚠️ {len(gardees)} questions vérifiées sur {len(questions)} : seules elles sont évaluées.")
    return gardees


def acceptes(q: dict) -> set[str]:
    """Les articles comptés comme bons pour une question."""
    return set(q.get("articles", [])) | set(q.get("aussi_acceptes", []))


def rang(trouves: list[str], bons: set[str]) -> int | None:
    """Place (1, 2…) du premier bon article dans la liste, ou None."""
    for i, article in enumerate(trouves, start=1):
        if article in bons:
            return i
    return None


def normaliser(texte: str) -> str:
    texte = texte.replace("’", "'").replace("\u00a0", " ").replace("\u202f", " ")
    texte = re.sub(r"\b1(er|ᵉʳ)\b", "1", texte)  # « 1er mars » = « 1 mars »
    return re.sub(r"\s+", " ", texte).lower()


def contient_element(reponse: str, elements: list[str]) -> bool:
    """La réponse contient-elle au moins un des éléments attendus (« 3 mois », « trois mois »…) ?"""
    texte = normaliser(reponse)
    return any(normaliser(e) in texte for e in elements)


def ecrire_json(chemin: Path, donnees) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_suffix(".tmp")
    temporaire.write_text(json.dumps(donnees, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    temporaire.replace(chemin)  # le fichier n'est jamais à moitié écrit


def informations_essai(non_verifiees: bool) -> dict:
    return {"date": datetime.now().isoformat(timespec="seconds"), "questions_verifiees": not non_verifiees}


# ------------------------------------------------------------------
# Partie 1 : les 3 recherches
# ------------------------------------------------------------------

def evaluer_recherche(questions: list[dict], non_verifiees: bool) -> dict:
    import recherche
    from config import connexion

    avec_reponse = [q for q in questions if q["attendu"] == "reponse"]
    lignes = []
    # Version de la démo en ligne (fichiers, sans base) : résultats dans un autre fichier
    memoire = recherche.recherche_memoire.actif()
    fichier = RESULTATS / ("recherche_memoire.json" if memoire else "recherche.json")
    with (contextlib.nullcontext() if memoire else connexion()) as cnx, \
            (contextlib.nullcontext() if memoire else cnx.cursor()) as cur:
        for q in avec_reponse:
            ligne = {"id": q["id"], "question": q["question"]}
            for type_r in recherche.TYPES:
                debut = time.time()
                resultats = recherche.rechercher(q["question"], type_r, nb=10, cur=cur)
                ligne[type_r] = {"rang": rang([r.article_id for r in resultats], acceptes(q)),
                                 "duree_s": round(time.time() - debut, 3)}
            lignes.append(ligne)
            print(q["id"], " ".join(f"{t}={ligne[t]['rang']}" for t in recherche.TYPES))

    sortie = {"essai": informations_essai(non_verifiees), "nb_top": NB_TOP, "questions": lignes}
    if memoire:
        sortie["essai"]["version"] = "démo en ligne : fichiers en mémoire, mots-clés classés par BM25"
    ecrire_json(fichier, sortie)
    print(f"Écrit : {fichier.relative_to(RACINE)}")
    return sortie


# ------------------------------------------------------------------
# Partie 2 : l'assistant complet
# ------------------------------------------------------------------

def juger(q: dict, r: dict) -> dict:
    """Compare la réponse de l'assistant à ce qui est attendu (règles simples, sans modèle)."""
    bons = acceptes(q)
    jugement = {"refus": r["refus"], "motif": r["motif"]}
    if q["attendu"] == "refus":
        jugement["bon_refus"] = r["refus"]
        jugement["bon_motif"] = r["refus"] and r["motif"] == q["motif_attendu"]
        return jugement
    cites = set(r.get("articles_cites", []))
    jugement.update({
        "rang_article_trouve": rang(r.get("articles_trouves", []), bons),
        "bon_article_cite": bool(cites & bons),
        "cite_un_autre_article": bool(cites - bons),
        "element_present": (not r["refus"]) and contient_element(r["reponse"], q["elements"]),
        "refus_a_tort": r["refus"],
    })
    jugement["juste"] = jugement["bon_article_cite"] and jugement["element_present"]
    return jugement


def demander_avec_attente(demander, question: str, attendre: bool, dormir=time.sleep) -> tuple[dict, int]:
    """Pose la question. Avec `attendre`, patiente et recommence si la limite de Groq est atteinte ou si
    le réseau est coupé. Renvoie la réponse et le nombre de pannes (les attentes de quota n'en sont pas)."""
    import llm

    pannes = 0
    while True:
        try:
            return demander(question, "hybride"), pannes
        except llm.LimiteAtteinte as e:
            if not attendre:
                raise
            pause = ATTENTE_JOUR_S if e.attente_s > llm.ATTENTE_MAX_S else ATTENTE_MINUTE_S
            print(f"⏸️ {datetime.now():%d/%m %H:%M} Quota Groq vide, reprise dans {pause // 60} min.", flush=True)
        except httpx.HTTPError as e:
            code = e.response.status_code if isinstance(e, httpx.HTTPStatusError) else None
            if not attendre or code in (401, 403) or pannes == PANNES_MAX:
                raise
            pannes, pause = pannes + 1, ATTENTE_MINUTE_S
            print(f"⚠️ {datetime.now():%d/%m %H:%M} {type(e).__name__} ({code or 'réseau'}), essai {pannes}.", flush=True)
        dormir(pause)


def evaluer_assistant(questions: list[dict], fournisseur: str, non_verifiees: bool, attendre: bool = False) -> None:
    os.environ["LLM_FOURNISSEUR"] = fournisseur  # avant d'importer assistant / llm
    import assistant
    import llm
    import recherche_memoire

    nom, modele = llm.fournisseur_actif()
    en_ligne = recherche_memoire.actif()  # recherche de la démo en ligne : résultats dans un autre fichier
    chemin = RESULTATS / f"assistant_{nom}_v{assistant.VERSION}{'_en_ligne' if en_ligne else ''}.json"
    if chemin.exists():
        sortie = json.loads(chemin.read_text(encoding="utf-8"))
        if sortie["essai"]["questions_verifiees"] != (not non_verifiees):
            raise SystemExit(f"{chemin.name} vient d'un autre type d'essai (vérifié / non vérifié) : "
                             "supprime-le pour recommencer.")
    else:
        sortie = {"essai": {**informations_essai(non_verifiees), "fournisseur": nom, "modele": modele,
                            "version": assistant.VERSION,
                            **({"note": "Recherche de la démo en ligne : fichiers en mémoire, mots-clés classés par BM25."}
                               if en_ligne else {})},
                  "questions": {}}
    faites = sortie["questions"]
    a_faire = [q for q in questions if q["id"] not in faites]
    print(f"{nom} {modele} : {len(faites)} questions déjà faites, {len(a_faire)} à faire.")

    for i, q in enumerate(a_faire):
        if nom == "groq" and i > 0:
            time.sleep(PAUSE_GROQ_S)
        try:
            r, pannes = demander_avec_attente(assistant.demander, q["question"], attendre)
        except llm.LimiteAtteinte as e:
            print(f"⏸️ {e} Résultats gardés : relance la même commande plus tard pour continuer.")
            break
        faites[q["id"]] = {
            "question": q["question"], "attendu": q["attendu"],
            "reformulation": r["reformulation"], "reponse": r["reponse"],
            "articles_trouves": r["articles_trouves"][:NB_TOP], "articles_cites": r["articles_cites"],
            "duree_s": r["duree_s"], "jetons_entree": r["jetons_entree"], "jetons_sortie": r["jetons_sortie"],
            "nb_appels_modele": sum(1 for e in r["etapes"] if e["jetons_entree"] or e["jetons_sortie"]),
            **({"pannes": pannes} if pannes else {}),
            "jugement": juger(q, r),
        }
        ecrire_json(chemin, sortie)
        j = faites[q["id"]]["jugement"]
        etat = ("refus ✅" if j.get("bon_refus") else "refus ❌") if q["attendu"] == "refus" else \
               ("juste ✅" if j["juste"] else "à revoir ❌")
        print(f"{q['id']} {etat} ({r['duree_s']} s)", flush=True)
    print(f"Écrit : {chemin.relative_to(RACINE)} ({len(faites)}/{len(questions)} questions)")


# ------------------------------------------------------------------
# Partie 3 : le rapport
# ------------------------------------------------------------------

def pourcent(n: int, total: int) -> str:
    return f"{n}/{total} ({100 * n / total:.0f} %)" if total else "–"


def rapport() -> None:
    lignes = ["# Résultats de l'évaluation", "",
              "> Fichier créé par `src/evaluer.py rapport`. Ne pas modifier à la main.", ""]

    for chemin, titre in ((RESULTATS / "recherche.json", "Les 3 recherches"),
                          (RESULTATS / "recherche_memoire.json", "Les 3 recherches, version démo en ligne (sans base)")):
        if not chemin.exists():
            continue
        rech = json.loads(chemin.read_text(encoding="utf-8"))
        qs = rech["questions"]
        types = ["mots_cles", "sens", "hybride"]
        lignes += [f"## {titre} ({len(qs)} questions avec réponse)", "",
                   *([f"> {rech['essai']['version']}", ""] if rech["essai"].get("version") else []),
                   f"Essai du {rech['essai']['date']}"
                   + ("" if rech["essai"]["questions_verifiees"] else " — ⚠️ questions NON vérifiées"), "",
                   "| | Mots-clés | Sens | Hybride |", "|---|---|---|---|"]
        for libelle, limite in (("Bon article en 1re place", 1), ("Bon article dans les 3 premiers", 3),
                                (f"Bon article dans les {rech['nb_top']} premiers", rech["nb_top"])):
            cases = [pourcent(sum(1 for q in qs if q[t]["rang"] and q[t]["rang"] <= limite), len(qs)) for t in types]
            lignes.append(f"| {libelle} | " + " | ".join(cases) + " |")
        mrr = [statistics.mean(1 / q[t]["rang"] if q[t]["rang"] else 0 for q in qs) for t in types]
        lignes.append("| Score MRR (1 = toujours 1er) | " + " | ".join(f"{m:.2f}" for m in mrr) + " |")
        temps = [statistics.median(q[t]["duree_s"] for q in qs) for t in types]
        lignes.append("| Temps médian | " + " | ".join(f"{s:.2f} s" for s in temps) + " |")
        ratees = [q["id"] for q in qs if not q["hybride"]["rang"] or q["hybride"]["rang"] > rech["nb_top"]]
        lignes += ["", f"Questions où l'hybride ne trouve pas le bon article dans les {rech['nb_top']} premiers : "
                   + (", ".join(ratees) or "aucune"), ""]

    attendues = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}
    for fichier in sorted(RESULTATS.glob("assistant_*.json")):
        res = json.loads(fichier.read_text(encoding="utf-8"))
        # Le jugement est recalculé : la même règle pour tous les essais, anciens et nouveaux
        for qid, q in res["questions"].items():
            q["jugement"] = juger(attendues[qid], {"refus": q["jugement"]["refus"], "motif": q["jugement"]["motif"],
                                                   "articles_cites": q["articles_cites"],
                                                   "articles_trouves": q["articles_trouves"], "reponse": q["reponse"]})
        e, qs = res["essai"], list(res["questions"].values())
        avec = [q for q in qs if q["attendu"] == "reponse"]
        sans = [q for q in qs if q["attendu"] == "refus"]
        j = lambda q, cle: q["jugement"].get(cle)  # noqa: E731
        lignes += [f"## Assistant version {e.get('version', '?')} : {e['fournisseur']} ({e['modele']}), recherche hybride", "",
                   *([f"> {e['note']}", ""] if e.get("note") else []),
                   f"Essai du {e['date']}, {len(qs)} questions"
                   + ("" if e["questions_verifiees"] else " — ⚠️ questions NON vérifiées"), "",
                   "| Mesure | Résultat |", "|---|---|",
                   f"| Bon article parmi les 5 lus par l'assistant | {pourcent(sum(1 for q in avec if j(q, 'rang_article_trouve')), len(avec))} |",
                   f"| Bon article **cité** dans la réponse | {pourcent(sum(1 for q in avec if j(q, 'bon_article_cite')), len(avec))} |",
                   f"| Élément attendu présent (ex. « 3 mois ») | {pourcent(sum(1 for q in avec if j(q, 'element_present')), len(avec))} |",
                   f"| **Réponse juste** (bon article cité + élément présent) | {pourcent(sum(1 for q in avec if j(q, 'juste')), len(avec))} |",
                   f"| Refus alors que la réponse existe | {pourcent(sum(1 for q in avec if j(q, 'refus_a_tort')), len(avec))} |",
                   f"| **Bons refus** (question sans réponse) | {pourcent(sum(1 for q in sans if j(q, 'bon_refus')), len(sans))} |",
                   f"| Refus avec le bon motif | {pourcent(sum(1 for q in sans if j(q, 'bon_motif')), len(sans))} |"]
        if qs:
            durees = [q["duree_s"] for q in qs]
            jetons = sum(q["jetons_entree"] + q["jetons_sortie"] for q in qs)
            lignes += [f"| Temps par question (médiane / maximum) | {statistics.median(durees):.1f} s / {max(durees):.1f} s |",
                       f"| Jetons par question (moyenne) | {jetons / len(qs):.0f} |",
                       f"| Appels au modèle par question (moyenne) | {statistics.mean(q['nb_appels_modele'] for q in qs):.1f} |",
                       "| Coût | 0 € (" + ("modèle local" if e["fournisseur"] == "ollama" else "offre gratuite de Groq") + ") |"]
        a_revoir = [qid for qid, q in res["questions"].items()
                    if (q["attendu"] == "reponse" and not j(q, "juste")) or (q["attendu"] == "refus" and not j(q, "bon_refus"))]
        lignes += ["", "Questions à relire : " + (", ".join(sorted(a_revoir)) or "aucune"), ""]

    (RESULTATS / "rapport.md").parent.mkdir(parents=True, exist_ok=True)
    (RESULTATS / "rapport.md").write_text("\n".join(lignes), encoding="utf-8")
    print("\n".join(lignes))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Évaluation de Convention Claire")
    p.add_argument("partie", choices=["recherche", "assistant", "rapport"])
    p.add_argument("--fournisseur", choices=["ollama", "groq"], default="ollama")
    p.add_argument("--non-verifiees", action="store_true", help="essai avant la vérification des questions")
    p.add_argument("--attendre", action="store_true", help="patienter quand la limite de Groq est atteinte")
    p.add_argument("--max", type=int, default=None, help="n'évaluer que les N premières questions (essai)")
    a = p.parse_args()
    if a.partie == "rapport":
        return rapport()
    questions = charger_questions(a.non_verifiees)[: a.max]
    if a.partie == "recherche":
        evaluer_recherche(questions, a.non_verifiees)
    else:
        evaluer_assistant(questions, a.fournisseur, a.non_verifiees, a.attendre)


if __name__ == "__main__":
    main()
