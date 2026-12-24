"""
L'assistant Convention Claire (étape 8), construit avec LangGraph.

    masquer -> analyser -> chercher -> vérifier -> répondre
                  |                       |
                  +-----> refuser <-------+

- masquer  : retire les données personnelles (le reste ne voit que la question masquée) ;
- analyser : le modèle reformule la question avec les mots du droit et repère les
             questions hors champ (salaires minimaux, sujet sans rapport) ;
- chercher : recherche hybride (ou autre type) dans les articles qui s'appliquent ;
- vérifier : le modèle dit si les extraits trouvés suffisent pour répondre ;
- répondre : le modèle répond UNIQUEMENT avec les articles retenus, en les citant [1] ;
             le code ajoute les liens Légifrance, les avertissements et la source ;
- refuser  : message clair, sans invention.

Utilisation :
    .venv\\Scripts\\python.exe src\\assistant.py "Quelle est la durée du préavis d'un cadre ?"
"""

from __future__ import annotations

import re
import sys
import time
from datetime import date
from pathlib import Path
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

sys.path.insert(0, str(Path(__file__).resolve().parent))
import llm  # noqa: E402
import recherche  # noqa: E402
import suivi  # noqa: E402
from config import connexion  # noqa: E402
from masquage import masquer  # noqa: E402

AVERTISSEMENT = "Cet outil ne remplace pas un conseil juridique."
LIEN_SYNTEC = "https://www.legifrance.gouv.fr/conv_coll/id/KALICONT000005635173"
NB_ARTICLES = 5  # articles donnés au modèle pour vérifier
# Version 1 : l'étape « vérifier » ne lisait que 1 200 caractères par extrait. L'évaluation
# (étape 9) a montré des refus à tort : la règle était plus loin dans l'article.
# Version 2 : elle lit l'extrait entier (3 000 caractères au plus, voir nettoyage.decouper).
VERSION = "2"
TAILLE_EXTRAIT_VERIF = None  # None = extrait entier

# ------------------------------------------------------------------
# Les consignes données au modèle
# ------------------------------------------------------------------

CONSIGNE_ANALYSER = """Tu prépares une recherche dans la convention collective Syntec (IDCC 1486), \
qui s'applique aux bureaux d'études techniques, cabinets d'ingénieurs-conseils et sociétés de conseil.
Réponds UNIQUEMENT par un objet JSON avec deux clés :
- "reformulation" : la question réécrite en une phrase avec le vocabulaire d'une convention collective \
(exemples : « travailler depuis chez lui » -> « télétravail » ; « heures sup » -> « heures supplémentaires » ; \
« arrêt maladie » -> « maladie, incapacité temporaire de travail, maintien du salaire »). N'ajoute aucune \
information qui n'est pas dans la question.
- "hors_champ" : "salaires" si la question demande le MONTANT d'un salaire minimum, d'une grille de salaires \
ou de la valeur du point ; "sans_rapport" si la question n'a aucun rapport avec le travail, les salariés ou \
l'entreprise ; sinon null."""

CONSIGNE_VERIFIER = """Tu vérifies si des extraits d'une convention collective permettent de répondre à une question.
Ne te sers d'AUCUNE connaissance extérieure : seulement des extraits.
Réponds UNIQUEMENT par un objet JSON avec deux clés :
- "suffisant" : true si au moins un extrait contient une règle qui répond à la question, sinon false ;
- "articles" : la liste des numéros des extraits utiles (ex. [1, 3]), vide si aucun."""

CONSIGNE_REPONDRE = """Tu aides une responsable RH à lire sa convention collective (Syntec).
Règles :
1. Réponds en français simple, en 3 à 6 phrases.
2. Utilise UNIQUEMENT les articles fournis. N'invente aucune règle, aucune durée, aucun chiffre.
3. Après chaque information, cite l'article entre crochets avec son numéro dans la liste : [1], [2].
4. Si une règle dépend de la catégorie (ETAM, ingénieurs et cadres…) ou de l'ancienneté, dis-le.
5. Si les articles ne répondent qu'en partie, dis clairement ce qui manque.
6. Ne donne pas de conseil personnalisé et ne fais pas de calcul pour un cas précis."""


# ------------------------------------------------------------------
# L'état qui circule entre les étapes
# ------------------------------------------------------------------

class Etat(TypedDict, total=False):
    question: str                # question d'origine (jamais envoyée ailleurs)
    type_recherche: str
    question_masquee: str
    reformulation: str
    hors_champ: str | None
    resultats: list              # liste de recherche.Resultat
    retenus: list                # indices (1, 2…) des extraits utiles
    reponse: str
    refus: bool
    motif: str | None
    sources: list
    articles_cites: list         # articles vraiment cités [n] dans la réponse
    avertissements: list
    etapes: list                 # [{nom, duree_s, jetons_entree, jetons_sortie}]


def _noter(etat: Etat, nom: str, debut: float, rep: llm.ReponseLLM | None = None) -> list:
    etape = {"nom": nom, "duree_s": round(time.time() - debut, 2),
             "jetons_entree": rep.jetons_entree if rep else 0,
             "jetons_sortie": rep.jetons_sortie if rep else 0}
    return [*etat.get("etapes", []), etape]


def _appel_modele(nom: str, systeme: str, utilisateur: str, en_json: bool) -> llm.ReponseLLM:
    """Appelle le modèle et enregistre l'appel dans Langfuse (texte masqué)."""
    fournisseur, modele = llm.fournisseur_actif()
    with suivi.observation(nom, "generation", model=modele, input=utilisateur) as obs:
        rep = llm.generer(systeme, utilisateur, en_json)
        obs.update(output=rep.texte, usage_details={"input": rep.jetons_entree, "output": rep.jetons_sortie},
                   metadata={"fournisseur": fournisseur, "duree_s": round(rep.duree_s, 2)})
    return rep


# ------------------------------------------------------------------
# Les étapes
# ------------------------------------------------------------------

def etape_masquer(etat: Etat) -> Etat:
    debut = time.time()
    return {"question_masquee": masquer(etat["question"]), "etapes": _noter(etat, "masquer", debut)}


def etape_analyser(etat: Etat) -> Etat:
    debut = time.time()
    rep = _appel_modele("analyser", CONSIGNE_ANALYSER, etat["question_masquee"], en_json=True)
    donnees = llm.lire_json(rep.texte)
    hors_champ = donnees.get("hors_champ")
    return {
        "reformulation": str(donnees.get("reformulation") or "").strip(),
        "hors_champ": hors_champ if hors_champ in ("salaires", "sans_rapport") else None,
        "etapes": _noter(etat, "analyser", debut, rep),
    }


def _est_modification(r: recherche.Resultat) -> bool:
    """Article d'avenant qui modifie un autre article (son contenu est déjà intégré ailleurs)."""
    return bool(re.match(r"modification (de l|des articles)", r.titre.lower()))


def etape_chercher(etat: Etat) -> Etat:
    debut = time.time()
    texte = f"{etat['question_masquee']}\n{etat.get('reformulation', '')}".strip()
    with suivi.observation("chercher", "retriever", input=texte) as obs:
        trouves = recherche.rechercher(texte, etat.get("type_recherche", "hybride"), nb=NB_ARTICLES * 2)
        # Les articles « Modification de l'article… » passent après les autres (ordre gardé sinon)
        trouves = sorted(trouves, key=_est_modification)[:NB_ARTICLES]
        obs.update(output=[f"{r.nom} | {r.texte_titre}" for r in trouves])
    return {"resultats": trouves, "etapes": _noter(etat, "chercher", debut)}


def _extraits(resultats: list, taille: int | None = None) -> str:
    blocs = []
    for i, r in enumerate(resultats, start=1):
        texte = r.extrait if taille is None else r.extrait[:taille]
        blocs.append(f"[{i}] {r.nom} — {r.texte_titre}\n{texte}")
    return "\n\n".join(blocs)


def etape_verifier(etat: Etat) -> Etat:
    debut = time.time()
    resultats = etat["resultats"]
    if not resultats:
        return {"retenus": [], "etapes": _noter(etat, "vérifier", debut)}
    message = f"Question : {etat['question_masquee']}\n\nExtraits :\n{_extraits(resultats, TAILLE_EXTRAIT_VERIF)}"
    rep = _appel_modele("vérifier", CONSIGNE_VERIFIER, message, en_json=True)
    donnees = llm.lire_json(rep.texte)
    retenus = [int(n) for n in donnees.get("articles", []) if str(n).isdigit() and 1 <= int(n) <= len(resultats)]
    if not donnees.get("suffisant"):
        retenus = []
    return {"retenus": retenus, "etapes": _noter(etat, "vérifier", debut, rep)}


def _date_fr(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _source_et_avertissements(retenus_res: list, cites: list[int]) -> tuple[list, list]:
    sources, avertissements = [], []
    for n in cites:
        r = retenus_res[n - 1]
        sources.append({"n": n, "article_id": r.article_id, "nom": r.nom, "texte": r.texte_titre, "sections": r.sections,
                        "url": r.url, "etendu": r.etendu,
                        "date_fin": None if r.date_fin.year >= 2999 else r.date_fin.isoformat()})
        if r.etendu is False:
            avertissements.append(f"L'article [{n}] n'est pas étendu : il ne s'applique qu'aux entreprises "
                                  "adhérentes d'une organisation patronale signataire.")
        if r.date_fin.year < 2999:
            avertissements.append(f"L'article [{n}] cesse de s'appliquer le {_date_fr(r.date_fin)}.")
        if r.etendu is None and r.date_fin.year < 2999:
            avertissements.append(f"Pour l'article [{n}], l'extension n'est pas précisée : vérifiez sur Légifrance.")
    return sources, avertissements


def etape_repondre(etat: Etat) -> Etat:
    debut = time.time()
    retenus_res = [etat["resultats"][i - 1] for i in etat["retenus"]][:3]
    message = f"Question : {etat['question_masquee']}\n\nArticles :\n{_extraits(retenus_res)}"
    rep = _appel_modele("répondre", CONSIGNE_REPONDRE, message, en_json=False)
    # Les numéros cités par le modèle ; s'il n'en cite aucun, on montre tous les articles retenus
    cites = sorted({int(n) for n in re.findall(r"\[(\d+)\]", rep.texte) if 1 <= int(n) <= len(retenus_res)})
    sources, avertissements = _source_et_avertissements(retenus_res, cites or list(range(1, len(retenus_res) + 1)))
    if not cites:
        avertissements.append("La réponse ne cite pas d'article précis : lisez les articles ci-dessous.")
    return {"reponse": rep.texte, "refus": False, "motif": None, "sources": sources,
            "articles_cites": [retenus_res[n - 1].article_id for n in cites],
            "avertissements": avertissements, "etapes": _noter(etat, "répondre", debut, rep)}


MESSAGES_REFUS = {
    "salaires": ("Les grilles de salaires minimaux ne sont pas traitées par cette version : plusieurs grilles "
                 "anciennes restent marquées « en vigueur » dans la base officielle, et je risquerais de vous "
                 f"donner un montant périmé. Consultez les textes « Salaires » de la convention Syntec sur "
                 f"Légifrance : {LIEN_SYNTEC}"),
    "sans_rapport": ("Cette question ne semble pas porter sur la convention collective Syntec. "
                     "Je ne réponds qu'à partir de ses articles."),
    "insuffisant": ("Je n'ai pas trouvé la réponse dans la convention collective Syntec. La règle se trouve "
                    "peut-être dans le Code du travail, dans un accord de votre entreprise ou dans le contrat "
                    "de travail."),
}


def etape_refuser(etat: Etat) -> Etat:
    debut = time.time()
    motif = etat.get("hors_champ") or "insuffisant"
    sources = []
    if motif == "insuffisant":
        # On montre quand même les articles les plus proches, pour que l'utilisatrice vérifie
        for i, r in enumerate(etat.get("resultats", [])[:3], start=1):
            sources.append({"n": i, "article_id": r.article_id, "nom": r.nom, "texte": r.texte_titre, "sections": r.sections,
                            "url": r.url, "etendu": r.etendu, "date_fin": None})
    return {"reponse": MESSAGES_REFUS[motif], "refus": True, "motif": motif, "sources": sources,
            "avertissements": [], "etapes": _noter(etat, "refuser", debut)}


# ------------------------------------------------------------------
# Le graphe
# ------------------------------------------------------------------

def construire_graphe():
    g = StateGraph(Etat)
    g.add_node("masquer", etape_masquer)
    g.add_node("analyser", etape_analyser)
    g.add_node("chercher", etape_chercher)
    g.add_node("verifier", etape_verifier)
    g.add_node("repondre", etape_repondre)
    g.add_node("refuser", etape_refuser)
    g.add_edge(START, "masquer")
    g.add_edge("masquer", "analyser")
    g.add_conditional_edges("analyser", lambda e: "refuser" if e.get("hors_champ") else "chercher",
                            ["chercher", "refuser"])
    g.add_edge("chercher", "verifier")
    g.add_conditional_edges("verifier", lambda e: "repondre" if e.get("retenus") else "refuser",
                            ["repondre", "refuser"])
    g.add_edge("repondre", END)
    g.add_edge("refuser", END)
    return g.compile()


_graphe = None


def date_donnees() -> str | None:
    """La date des données (table source), pour « Textes à jour au … »."""
    if recherche.recherche_memoire.actif():
        return recherche.recherche_memoire.date_donnees()
    try:
        with connexion() as cnx:
            ligne = cnx.execute("SELECT date_donnees FROM source WHERE idcc = '1486'").fetchone()
        return ligne[0].isoformat() if ligne else None
    except Exception:
        return None


def demander(question: str, type_recherche: str = "hybride") -> dict:
    """Pose une question à l'assistant. Renvoie la réponse et tout ce qu'il faut pour l'afficher."""
    global _graphe
    if _graphe is None:
        _graphe = construire_graphe()
    debut = time.time()
    question_masquee = masquer(question)
    fournisseur, modele = llm.fournisseur_actif()
    with suivi.observation("question", "chain", input=question_masquee,
                           metadata={"type_recherche": type_recherche, "fournisseur": fournisseur}) as obs:
        etat = _graphe.invoke({"question": question, "type_recherche": type_recherche, "etapes": []})
        obs.update(output={"reponse": etat["reponse"], "refus": etat["refus"], "motif": etat.get("motif")})
    suivi.envoyer()
    return {
        "question_masquee": etat["question_masquee"],
        "reformulation": etat.get("reformulation", ""),
        "reponse": etat["reponse"],
        "refus": etat["refus"],
        "motif": etat.get("motif"),
        "sources": etat.get("sources", []),
        "articles_cites": etat.get("articles_cites", []),
        "avertissements": etat.get("avertissements", []),
        "avertissement_juridique": AVERTISSEMENT,
        "source_donnees": f"Textes : DILA, base KALI, Licence Ouverte. Données à jour au {date_donnees() or '?'}.",
        "articles_trouves": [r.article_id for r in etat.get("resultats", [])],
        "type_recherche": type_recherche,
        "fournisseur": fournisseur,
        "modele": modele,
        "etapes": etat["etapes"],
        "duree_s": round(time.time() - debut, 2),
        "jetons_entree": sum(e["jetons_entree"] for e in etat["etapes"]),
        "jetons_sortie": sum(e["jetons_sortie"] for e in etat["etapes"]),
    }


def afficher(resultat: dict) -> str:
    """Mise en forme texte de la réponse (terminal)."""
    lignes = [resultat["reponse"], ""]
    for s in resultat["sources"]:
        lignes.append(f"[{s['n']}] {s['nom']} — {s['texte']}")
        if s["sections"]:
            lignes.append(f"    {s['sections']}")
        lignes.append(f"    {s['url']}")
    for a in resultat["avertissements"]:
        lignes.append(f"⚠️ {a}")
    lignes += ["", f"⚖️ {resultat['avertissement_juridique']}", resultat["source_donnees"],
               f"({resultat['fournisseur']} {resultat['modele']}, {resultat['duree_s']} s, "
               f"{resultat['jetons_entree']} + {resultat['jetons_sortie']} jetons)"]
    return "\n".join(lignes)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(afficher(demander(" ".join(sys.argv[1:]) or "Quelle est la durée du préavis d'un cadre ?")))
