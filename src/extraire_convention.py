"""
Extrait des archives KALI (DILA) uniquement les fichiers d'une convention collective.

Pourquoi : l'archive complète contient environ 500 000 petits fichiers XML.
Tout extraire sous Windows est très lent. On lit donc chaque archive une seule
fois et on ne garde que les fichiers qui concernent la convention choisie.

Ordre de lecture :
  1. le stock complet (data/raw/Freemium_kali_global_*.tar.gz, le plus récent) ;
  2. puis les mises à jour quotidiennes (data/raw/maj/KALI_*.tar.gz), de la plus
     ancienne à la plus récente : un fichier plus récent remplace l'ancien, et
     les fichiers listés dans « liste_suppression_kali.dat » sont supprimés.

Utilisation :
    python src/extraire_convention.py --idcc 1486
    python src/extraire_convention.py --idcc 1486 --sans-maj   (stock seulement)

Résultat : data/conventions/<idcc>/... et data/conventions/<idcc>/source.json
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import tarfile
import time
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_RAW = RACINE / "data" / "raw"
URL_KALI = "https://echanges.dila.gouv.fr/OPENDATA/KALI/"
RE_ID = re.compile(rb"KALI(?:CONT|TEXT)\d{12}")


class Extracteur:
    def __init__(self, idcc: str, sortie: Path) -> None:
        self.marque_conteneur = f"<NUM>{idcc}</NUM>".encode()
        self.sortie = sortie
        self.ids_conteneurs: set[bytes] = set()
        self.ids_textes: set[bytes] = set()
        self.ecrits = 0
        self.supprimes = 0

    @staticmethod
    def chemin_relatif(nom: str) -> Path | None:
        """« …/kali/global/article/KALI/… » -> « article/KALI/… »."""
        morceaux = nom.split("/")
        if "global" not in morceaux:
            return None
        return Path(*morceaux[morceaux.index("global") + 1:])

    def traiter(self, nom: str, contenu: bytes) -> None:
        relatif = self.chemin_relatif(nom)
        if relatif is None:
            return
        if relatif.parts[0] == "conteneur":
            if self.marque_conteneur not in contenu:
                return
            self.ids_conteneurs.add(re.search(rb"<ID>(KALICONT\d+)</ID>", contenu).group(1))
            self.ids_textes.update(re.findall(rb'idtxt="(KALITEXT\d+)"', contenu))
        else:
            if not self.ids_conteneurs:
                raise RuntimeError(f"Fichier {nom} lu avant le conteneur de la convention.")
            # Un article ou une section cite son conteneur ; un texte, son propre identifiant.
            ids_cites = set(RE_ID.findall(contenu))
            if not (ids_cites & self.ids_conteneurs or ids_cites & self.ids_textes):
                return
        cible = self.sortie / relatif
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(contenu)
        self.ecrits += 1

    def supprimer(self, liste: bytes) -> None:
        for ligne in liste.decode("utf-8").splitlines():
            relatif = self.chemin_relatif(ligne.strip())
            if relatif is not None:
                cible = self.sortie / relatif.with_suffix(".xml")
                if cible.exists():
                    cible.unlink()
                    self.supprimes += 1


def lire_stock(archive: Path, extracteur: Extracteur) -> None:
    """Le stock est gros : on le lit en flux. Ses conteneurs viennent en premier."""
    debut, vus = time.time(), 0
    with tarfile.open(archive, "r:gz") as tar:
        for membre in tar:
            if membre.isfile() and membre.name.endswith(".xml"):
                extracteur.traiter(membre.name, tar.extractfile(membre).read())
                vus += 1
                if vus % 100_000 == 0:
                    print(f"  {vus} fichiers lus ({time.time() - debut:.0f} s)")
    print(f"  stock lu : {vus} fichiers XML en {time.time() - debut:.0f} s")


def lire_maj(archive: Path, extracteur: Extracteur) -> None:
    """Une mise à jour est petite : on la lit en entier, conteneurs d'abord."""
    with tarfile.open(archive, "r:gz") as tar:
        fichiers = [(m.name, tar.extractfile(m).read()) for m in tar if m.isfile()]
    fichiers.sort(key=lambda f: "/conteneur/" not in f[0])
    for nom, contenu in fichiers:
        if nom.endswith(".xml"):
            extracteur.traiter(nom, contenu)
        elif nom.endswith("liste_suppression_kali.dat"):
            extracteur.supprimer(contenu)


def date_archive(archive: Path) -> date:
    """« KALI_20261222-213619.tar.gz » -> 2026-12-22."""
    jour = re.search(r"(\d{8})-\d{6}", archive.name).group(1)
    return date(int(jour[:4]), int(jour[4:6]), int(jour[6:]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--idcc", required=True, help="Numéro IDCC, par exemple 1486 pour Syntec")
    parser.add_argument("--sans-maj", action="store_true", help="ignorer les mises à jour quotidiennes")
    args = parser.parse_args()

    stocks = sorted(DOSSIER_RAW.glob("Freemium_kali_global_*.tar.gz"))
    if not stocks:
        raise SystemExit(f"Aucun stock KALI dans {DOSSIER_RAW}. Voir docs/02_faisabilite.md.")
    stock = stocks[-1]
    maj = [] if args.sans_maj else [a for a in sorted((DOSSIER_RAW / "maj").glob("KALI_*.tar.gz"))
                                    if date_archive(a) > date_archive(stock)]

    # On repart d'un dossier vide pour ne garder aucun fichier d'une ancienne extraction
    sortie = RACINE / "data" / "conventions" / args.idcc
    if sortie.exists():
        shutil.rmtree(sortie)
    sortie.mkdir(parents=True)

    extracteur = Extracteur(args.idcc, sortie)
    print(f"Stock : {stock.name}")
    lire_stock(stock, extracteur)
    for archive in maj:
        lire_maj(archive, extracteur)
    print(f"Mises à jour appliquées : {len(maj)}")

    archives = [stock, *maj]
    source = {
        "idcc": args.idcc,
        "producteur": "DILA",
        "url_telechargement": URL_KALI,
        "fichiers": [a.name for a in archives],
        "date_donnees": date_archive(archives[-1]).isoformat(),
        "conteneurs": sorted(i.decode() for i in extracteur.ids_conteneurs),
    }
    (sortie / "source.json").write_text(json.dumps(source, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Conteneur(s) : {source['conteneurs']}")
    print(f"Textes listés dans le(s) conteneur(s) : {len(extracteur.ids_textes)}")
    for type_fichier in ("conteneur", "texte", "section_ta", "article"):
        n = sum(1 for _ in (sortie / type_fichier).rglob("*.xml")) if (sortie / type_fichier).exists() else 0
        print(f"  {type_fichier:<11} : {n} fichiers")
    print(f"Fichiers supprimés par les mises à jour : {extracteur.supprimes}")
    print(f"Données à jour au {source['date_donnees']}")


if __name__ == "__main__":
    main()
