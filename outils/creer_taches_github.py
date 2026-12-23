"""
Crée les tâches du projet dans GitHub, puis les range dans un tableau
GitHub Projects nommé "Convention Claire".

Il utilise l'outil officiel `gh` (GitHub CLI). Tu dois d'abord t'y connecter
avec `gh auth login`. Le script ne demande et ne stocke aucun mot de passe.

Utilisation (depuis le dossier du projet) :
    python outils\\creer_taches_github.py --simulation   (n'envoie rien)
    python outils\\creer_taches_github.py                (crée vraiment)

On peut le relancer une fois qu'il est TERMINÉ : une tâche qui existe déjà
n'est pas recréée. Mais ne le lance jamais deux fois EN MÊME TEMPS : il lit la
liste des tâches existantes une seule fois au début, donc deux lancements
simultanés créent des doublons. Il est lent (plusieurs secondes par tâche) :
attends le message "Terminé".
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from taches import ETAPES, TACHES

NOM_PROJET = "Convention Claire"
COULEURS = ["0e8a16", "1d76db", "5319e7", "b60205", "d93f0b", "fbca04", "006b75"]


def nom_label(etape: int) -> str:
    if etape == 99:
        return "plus tard"
    return f"étape {etape} - {ETAPES[etape]}"


def gh(*args: str) -> str:
    """Lance une commande gh et renvoie ce qu'elle affiche."""
    resultat = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if resultat.returncode != 0:
        raise SystemExit(f"Erreur avec : gh {' '.join(args)}\n{resultat.stderr.strip()}")
    return resultat.stdout.strip()


def trouver_depot() -> str:
    """Lit l'adresse du dépôt GitHub dans la configuration Git (ex. Imranch4/Convention-Claire)."""
    url = subprocess.run(["git", "remote", "get-url", "origin"],
                         capture_output=True, text=True).stdout.strip()
    trouve = re.search(r"github\.com[:/](.+?)(\.git)?$", url)
    if not trouve:
        raise SystemExit(f"Dépôt GitHub introuvable dans : {url!r}")
    return trouve.group(1)


def simulation(depot: str) -> None:
    print(f"SIMULATION : rien n'est envoyé à GitHub. Dépôt : {depot}")
    print(f"Tableau GitHub Projects : {NOM_PROJET}")
    print(f"Étiquettes : {len(ETAPES)}")
    for etape in ETAPES:
        print(f"  - {nom_label(etape)}")
    print(f"Tâches : {len(TACHES)} (dont {sum(t[3] for t in TACHES)} déjà faites)")
    for etape, titre, _, fait in TACHES:
        print(f"  [{'fait' if fait else 'à faire'}] [{etape}] {titre}")


def creer_pour_de_vrai(depot: str) -> None:
    proprietaire = depot.split("/")[0]

    # 1. Vérifier la connexion (gh affiche une erreur claire sinon)
    gh("auth", "status")

    # 2. Les étiquettes (labels), une par étape
    for i, etape in enumerate(ETAPES):
        gh("label", "create", nom_label(etape), "--repo", depot,
           "--color", COULEURS[i % len(COULEURS)], "--force")
    print(f"Étiquettes prêtes : {len(ETAPES)}")

    # 3. Le tableau GitHub Projects (réutilisé s'il existe déjà)
    projets = json.loads(gh("project", "list", "--owner", proprietaire, "--format", "json"))
    projet = next((p for p in projets["projects"] if p["title"] == NOM_PROJET), None)
    if projet is None:
        projet = json.loads(gh("project", "create", "--owner", proprietaire,
                               "--title", NOM_PROJET, "--format", "json"))
        print(f"Tableau créé : {projet['url']}")
    numero, id_projet = str(projet["number"]), projet["id"]
    gh("project", "link", numero, "--owner", proprietaire, "--repo", depot)

    # 4. La colonne "Status" du tableau et ses choix (Todo, In Progress, Done)
    champs = json.loads(gh("project", "field-list", numero, "--owner", proprietaire,
                           "--format", "json"))
    statut = next(c for c in champs["fields"] if c["name"] == "Status")
    options = {o["name"]: o["id"] for o in statut["options"]}

    # 5. Les tâches (issues), sans doublon
    existantes = json.loads(gh("issue", "list", "--repo", depot, "--state", "all",
                               "--limit", "500", "--json", "title,url"))
    url_par_titre = {i["title"]: i["url"] for i in existantes}

    for etape, titre, description, fait in TACHES:
        titre_complet = f"[{etape}] {titre}"
        url = url_par_titre.get(titre_complet)
        if url is None:
            url = gh("issue", "create", "--repo", depot, "--title", titre_complet,
                     "--body", description, "--label", nom_label(etape))
            if fait:
                gh("issue", "close", url, "--reason", "completed")
            print(f"Créée : {titre_complet}")
        else:
            print(f"Déjà là : {titre_complet}")

        element = json.loads(gh("project", "item-add", numero, "--owner", proprietaire,
                                "--url", url, "--format", "json"))
        colonne = "Done" if fait else "Todo"
        gh("project", "item-edit", "--id", element["id"], "--project-id", id_projet,
           "--field-id", statut["id"], "--single-select-option-id", options[colonne])

    print(f"\nTerminé. Ouvre le tableau : {projet.get('url', '(voir l’onglet Projects du dépôt)')}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Crée les tâches GitHub du projet")
    parser.add_argument("--simulation", action="store_true",
                        help="affiche ce qui serait créé, sans rien envoyer")
    args = parser.parse_args()

    depot = trouver_depot()
    if args.simulation:
        simulation(depot)
        return
    if shutil.which("gh") is None:
        raise SystemExit("L'outil gh n'est pas installé. Voir docs/05_organisation.md.")

    # Verrou : empêche deux lancements en même temps (cause des doublons sur Réno-Prix)
    verrou = Path(__file__).with_name(".creation_en_cours")
    try:
        verrou.touch(exist_ok=False)
    except FileExistsError:
        raise SystemExit(f"Le script tourne déjà (fichier {verrou.name}). "
                         "Attends « Terminé », ou supprime ce fichier s'il reste après un plantage.")
    try:
        creer_pour_de_vrai(depot)
    finally:
        verrou.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
