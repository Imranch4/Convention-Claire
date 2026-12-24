"""
L'interface web de Convention Claire (étape 10), avec Gradio.

Lancer (depuis le dossier du projet) :
    .venv\\Scripts\\python.exe src\\interface.py
puis ouvrir http://127.0.0.1:7860

Vie privée : les questions ne sont ni enregistrées, ni gardées dans un historique
(run_history=False, pas de « flagging », statistiques Gradio désactivées).
"""

from __future__ import annotations

import os
import sys
from html import escape
from pathlib import Path

os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

import gradio as gr  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assistant  # noqa: E402
import llm  # noqa: E402

NOMS_RECHERCHE = {"Hybride (mots-clés + sens)": "hybride", "Par le sens": "sens", "Par mots-clés": "mots_cles"}

EXEMPLES = [
    "Quelle est la durée du préavis de démission d'un cadre ?",
    "Combien de jours de congé pour un mariage ?",
    "Un salarié peut-il travailler depuis chez lui ?",
    "Un cadre en arrêt maladie garde-t-il son salaire ?",
    "Combien de jours par an au maximum pour un cadre au forfait jours ?",
]

PRESENTATION = f"""
# ⚖️ Convention Claire

Posez une question sur la **convention collective Syntec** (IDCC 1486 : bureaux d'études,
ingénierie, conseil, numérique). L'outil cherche dans les articles **en vigueur**, vérifie
qu'ils répondent, puis répond **en citant l'article** et son lien Légifrance.
S'il ne trouve pas, il le dit.

> **{assistant.AVERTISSEMENT}** Vérifiez toujours l'article cité avant de l'appliquer.
"""

PIED = """
---
<small>Textes : DILA, base KALI (Licence Ouverte), données du {date}. Les salaires minimaux ne
sont pas traités dans cette version. N'écrivez pas de nom ni de donnée personnelle : ils sont
masqués avant tout traitement, mais le plus simple est de ne pas en mettre.
Les questions ne sont pas enregistrées.</small>
"""


def mettre_en_forme(r: dict) -> str:
    """La réponse en Markdown : texte, sources avec liens, avertissements, mentions obligatoires."""
    titre = "### ❌ Pas de réponse sûre" if r["refus"] else "### Réponse"
    lignes = [titre, "", r["reponse"], ""]
    if r["sources"]:
        lignes.append("**Articles les plus proches, à vérifier vous-même :**" if r["refus"] else "**Sources :**")
        for s in r["sources"]:
            ligne = f"- [{s['n']}] [{s['nom']}]({s['url']}) — {escape(s['texte'])}"
            if s.get("sections"):
                ligne += f"  \n  <small>{escape(s['sections'])}</small>"
            lignes.append(ligne)
        lignes.append("")
    for a in r["avertissements"]:
        lignes.append(f"> ⚠️ {a}")
    if r["avertissements"]:
        lignes.append("")
    lignes += [f"**⚖️ {r['avertissement_juridique']}**", "",
               f"<small>{r['source_donnees']} — Réponse en {r['duree_s']} s "
               f"({r['fournisseur']}, {r['modele']}).</small>"]
    return "\n".join(lignes)


def repondre(question: str, nom_recherche: str) -> str:
    question = (question or "").strip()
    if len(question) < 3:
        return "Écrivez une question (au moins 3 caractères)."
    if len(question) > 1000:
        return "Question trop longue (1 000 caractères au maximum)."
    try:
        return mettre_en_forme(assistant.demander(question, NOMS_RECHERCHE[nom_recherche]))
    except llm.LimiteAtteinte:
        return ("⏳ Trop de questions en ce moment : la limite gratuite du modèle est atteinte. "
                "Réessayez dans quelques minutes (ou demain).")
    except Exception as erreur:  # on n'affiche jamais la question dans l'erreur
        return f"Désolé, une erreur est survenue ({type(erreur).__name__}). Réessayez plus tard."


def construire() -> gr.Blocks:
    with gr.Blocks(title="Convention Claire", analytics_enabled=False) as demo:
        gr.Markdown(PRESENTATION)
        with gr.Row():
            with gr.Column(scale=3):
                question = gr.Textbox(label="Votre question", lines=3, max_length=1000,
                                      placeholder="Ex. : Combien de jours de congé pour la naissance d'un enfant ?")
            with gr.Column(scale=1):
                recherche = gr.Radio(list(NOMS_RECHERCHE), value="Hybride (mots-clés + sens)",
                                     label="Type de recherche")
                bouton = gr.Button("Chercher la règle", variant="primary")
        gr.Examples(EXEMPLES, inputs=question, label="Exemples de questions")
        resultat = gr.Markdown()
        gr.Markdown(PIED.format(date=assistant.date_donnees() or "?"))
        bouton.click(repondre, [question, recherche], resultat)
        question.submit(repondre, [question, recherche], resultat)
    return demo


if __name__ == "__main__":
    construire().queue(default_concurrency_limit=2).launch(
        server_name=os.getenv("GRADIO_SERVER_NAME", "127.0.0.1"),
        server_port=int(os.getenv("GRADIO_SERVER_PORT", "7860")),
        run_history=False,
    )
