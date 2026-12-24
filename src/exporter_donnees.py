"""
Export de la base vers des fichiers, pour la démo en ligne (étape 10).

Sur Hugging Face (offre gratuite ZeroGPU), l'application ne peut pas joindre une base
PostgreSQL : seules les connexions sur les ports 80, 443 et 8080 sont permises. On copie
donc dans des fichiers tout ce dont la recherche a besoin :

- morceaux.json : les morceaux cherchés (rubriques base + attache), avec les infos de
  leur article et leurs mots-clés tels que PostgreSQL les a calculés ;
- vecteurs.npy  : les vecteurs bge-m3 de ces morceaux (même ordre) ;
- info.json     : la date des données, la liste des mots vides français de PostgreSQL et
  les quelques mots dont la racine diffère entre PostgreSQL et la bibliothèque Python
  snowballstemmer (« époux », « française »…).

Ces fichiers ne vont pas sur GitHub (dossier deploiement/donnees/ dans .gitignore) :
on les régénère avec ce script.

Utilisation :
    .venv\\Scripts\\python.exe src\\exporter_donnees.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import RACINE, connexion  # noqa: E402
from recherche import CATEGORIES_CHERCHEES  # noqa: E402
from recherche_memoire import _sans_accents, racine  # noqa: E402

DOSSIER = RACINE / "deploiement" / "donnees"
CONTENEUR = "convention-claire-base"
FICHIER_MOTS_VIDES = "/usr/share/postgresql/18/tsearch_data/french.stop"


def mots_vides() -> list[str]:
    """La liste des mots vides utilisée par PostgreSQL (fichier du dictionnaire french_stem)."""
    sortie = subprocess.run(["docker", "exec", CONTENEUR, "cat", FICHIER_MOTS_VIDES],
                            capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return sorted({ligne.strip() for ligne in sortie.splitlines() if ligne.strip()})


def racines_differentes(cnx, textes: list[str], vides: set[str]) -> dict[str, str]:
    """Les mots des morceaux dont la racine PostgreSQL n'est pas celle de snowballstemmer."""
    mots = sorted({_sans_accents(m) for t in textes for m in re.findall(r"[^\W\d_]+", t.lower())} - vides)
    lignes = cnx.execute("SELECT w, ts_lexize('french_stem', w) FROM unnest(%s::text[]) w", (mots,)).fetchall()
    return {w: lex[0] for w, lex in lignes if lex and lex[0] != racine(w)}


def exporter() -> None:
    DOSSIER.mkdir(parents=True, exist_ok=True)
    with connexion() as cnx:
        lignes = cnx.execute(
            """
            SELECT m.id, a.id, a.num, coalesce(a.titre, ''), a.texte_titre, coalesce(a.sections, ''),
                   a.etendu, a.date_fin, a.url, m.texte, m.vecteur::text,
                   (SELECT json_object_agg(lexeme, cardinality(positions))
                      FROM unnest(m.mots_cles)) AS mots
            FROM morceaux m JOIN articles a ON a.id = m.article_id
            WHERE a.categorie = ANY(%s)
            ORDER BY m.id
            """,
            (CATEGORIES_CHERCHEES,),
        ).fetchall()
        date = cnx.execute("SELECT date_donnees FROM source WHERE idcc = '1486'").fetchone()[0]
        vides = mots_vides()
        racines_pg = racines_differentes(cnx, [ligne[9] for ligne in lignes], set(vides))

    morceaux, vecteurs = [], []
    for (mid, aid, num, titre, texte_titre, sections, etendu, date_fin, url, texte, vecteur, mots) in lignes:
        morceaux.append({"id": mid, "article_id": aid, "num": num or "", "titre": titre,
                         "texte_titre": texte_titre, "sections": sections, "etendu": etendu,
                         "date_fin": date_fin.isoformat(), "url": url, "texte": texte, "mots": mots or {}})
        vecteurs.append(json.loads(vecteur))

    v = np.asarray(vecteurs, dtype=np.float32)
    v /= np.linalg.norm(v, axis=1, keepdims=True)  # vecteurs de longueur 1 : produit = cosinus
    np.save(DOSSIER / "vecteurs.npy", v)
    (DOSSIER / "morceaux.json").write_text(json.dumps(morceaux, ensure_ascii=False), encoding="utf-8")
    (DOSSIER / "info.json").write_text(json.dumps(
        {"date_donnees": date.isoformat(), "categories": CATEGORIES_CHERCHEES, "mots_vides": vides,
         "racines_pg": racines_pg},
        ensure_ascii=False, indent=1), encoding="utf-8")
    articles = len({m["article_id"] for m in morceaux})
    print(f"Écrit dans {DOSSIER} : {len(morceaux)} morceaux, {articles} articles, vecteurs {v.shape}, "
          f"{len(racines_pg)} racines PostgreSQL gardées.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    exporter()
