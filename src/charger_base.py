"""
Charge une convention extraite dans PostgreSQL : nettoyage, découpage, vecteurs.

Utilisation (depuis le dossier du projet) :
    .venv\\Scripts\\python.exe src\\charger_base.py --idcc 1486 --simulation   (sans base)
    .venv\\Scripts\\python.exe src\\charger_base.py --idcc 1486                (charge vraiment)

On peut le relancer : les anciennes lignes de la convention sont d'abord effacées.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

import httpx
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nettoyage import (Article, chemin_sections, decouper, en_tete, lire_article,  # noqa: E402
                       lire_categories, lire_sections, lire_texte, raison_exclusion)

RACINE = Path(__file__).resolve().parent.parent
TAILLE_MAX_MORCEAU = 3000  # caractères
TAILLE_LOT_VECTEURS = 16  # morceaux envoyés à Ollama en une fois


def preparer(idcc: str, aujourdhui: date) -> tuple[list[Article], Counter, dict]:
    """Lit, filtre et complète les articles. Renvoie (gardés, raisons d'exclusion, source)."""
    dossier = RACINE / "data" / "conventions" / idcc
    if not dossier.exists():
        raise SystemExit(f"Dossier introuvable : {dossier}. Lance d'abord src/extraire_convention.py.")

    textes = {t.id: t for t in map(lire_texte, (dossier / "texte" / "version").rglob("*.xml"))}
    article_vers_section, sections = lire_sections(dossier / "section_ta")
    categories = {}
    for chemin_conteneur in (dossier / "conteneur").rglob("*.xml"):
        categories.update(lire_categories(chemin_conteneur))

    gardes, exclusions = [], Counter()
    for chemin in sorted((dossier / "article").rglob("*.xml")):
        article = lire_article(chemin)
        raison = raison_exclusion(article, textes, aujourdhui)
        if raison:
            exclusions[raison] += 1
            continue
        texte = textes[article.texte_id]
        article.texte_titre = texte.titre
        article.texte_nature = texte.nature
        article.sections = chemin_sections(article.id, article_vers_section, sections)
        article.categorie = categories.get(article.texte_id, "autre")
        gardes.append(article)

    source = json.loads((dossier / "source.json").read_text(encoding="utf-8"))
    return gardes, exclusions, source


def morceaux_de(article: Article) -> list[str]:
    tete = en_tete(article)
    return [f"{tete}\n\n{m}" for m in decouper(article.contenu, TAILLE_MAX_MORCEAU)]


def vecteurs(textes: list[str], url_ollama: str, modele: str) -> list[list[float]]:
    reponse = httpx.post(f"{url_ollama}/api/embed", json={"model": modele, "input": textes}, timeout=600)
    reponse.raise_for_status()
    return reponse.json()["embeddings"]


def afficher_bilan(gardes: list[Article], exclusions: Counter, source: dict) -> None:
    print(f"Source : {source['fichiers']} (données au {source['date_donnees']})")
    print(f"Articles gardés : {len(gardes)}")
    print("Articles écartés :")
    for raison, n in exclusions.most_common():
        print(f"  {raison:<35} {n}")
    nb_morceaux = [len(morceaux_de(a)) for a in gardes]
    print(f"Morceaux : {sum(nb_morceaux)} (articles découpés en plusieurs morceaux : "
          f"{sum(1 for n in nb_morceaux if n > 1)})")
    print(f"Étendus : {sum(1 for a in gardes if a.etendu is True)} | non étendus : "
          f"{sum(1 for a in gardes if a.etendu is False)} | inconnu ou sans objet : "
          f"{sum(1 for a in gardes if a.etendu is None)}")
    print("Catégories :", dict(Counter(a.categorie for a in gardes).most_common()))
    print(f"Avec une date de fin prévue : {sum(1 for a in gardes if a.date_fin.year < 2999)}")
    print(f"Articles sans numéro : {sum(1 for a in gardes if not a.num)}")
    print(f"Articles sans chemin de sections : {sum(1 for a in gardes if not a.sections)}")


def charger(idcc: str, gardes: list[Article], source: dict) -> None:
    import psycopg  # importé ici : la simulation n'en a pas besoin

    load_dotenv(RACINE / ".env")
    if os.getenv("POSTGRES_PASSWORD", "a_remplir") in ("", "a_remplir"):
        raise SystemExit("Mets ton propre mot de passe dans POSTGRES_PASSWORD (fichier .env), puis enregistre.")
    url_ollama = os.getenv("OLLAMA_URL", "http://localhost:11434")
    modele = os.getenv("MODELE_VECTEURS", "bge-m3")

    # 1. Tous les morceaux, puis leurs vecteurs (la partie la plus longue)
    lignes = [(a.id, i, texte) for a in gardes for i, texte in enumerate(morceaux_de(a), start=1)]
    print(f"Calcul des vecteurs de {len(lignes)} morceaux avec {modele}…")
    debut = time.time()
    tous_vecteurs: list[list[float]] = []
    for i in range(0, len(lignes), TAILLE_LOT_VECTEURS):
        lot = [texte for _, _, texte in lignes[i:i + TAILLE_LOT_VECTEURS]]
        tous_vecteurs += vecteurs(lot, url_ollama, modele)
        fait = min(i + TAILLE_LOT_VECTEURS, len(lignes))
        if fait % 160 < TAILLE_LOT_VECTEURS or fait == len(lignes):
            print(f"  {fait}/{len(lignes)} ({time.time() - debut:.0f} s)")

    # 2. Écriture dans la base, en une seule transaction (tout ou rien)
    connexion = psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"), port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.getenv("POSTGRES_DB"), user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
    )
    with connexion, connexion.cursor() as cur:
        cur.execute("DELETE FROM articles WHERE idcc = %s", (idcc,))
        cur.execute("DELETE FROM source WHERE idcc = %s", (idcc,))
        cur.executemany(
            """INSERT INTO articles (id, idcc, num, titre, texte_id, texte_titre, texte_nature,
                   sections, categorie, etat, etendu, date_debut, date_fin, url, contenu)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            [(a.id, idcc, a.num, a.titre, a.texte_id, a.texte_titre, a.texte_nature, a.sections,
              a.categorie, a.etat, a.etendu, a.date_debut, a.date_fin, a.url, a.contenu) for a in gardes],
        )
        cur.executemany(
            "INSERT INTO morceaux (article_id, ordre, texte, vecteur) VALUES (%s, %s, %s, %s::vector)",
            [(aid, ordre, texte, str(v)) for (aid, ordre, texte), v in zip(lignes, tous_vecteurs)],
        )
        cur.execute(
            """INSERT INTO source (idcc, producteur, url_telechargement, fichiers, date_donnees)
               VALUES (%s, %s, %s, %s, %s)""",
            (idcc, "DILA", source["url_telechargement"], ", ".join(source["fichiers"]),
             source["date_donnees"]),
        )
    print(f"Base remplie : {len(gardes)} articles, {len(lignes)} morceaux.")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--idcc", required=True)
    parser.add_argument("--simulation", action="store_true", help="nettoie et découpe, sans base")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today(),
                        help="date de référence pour « en vigueur » (par défaut : aujourd'hui)")
    args = parser.parse_args()

    gardes, exclusions, source = preparer(args.idcc, args.date)
    afficher_bilan(gardes, exclusions, source)
    if not args.simulation:
        charger(args.idcc, gardes, source)


if __name__ == "__main__":
    main()
