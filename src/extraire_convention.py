"""
Extrait d'une archive KALI (DILA) uniquement les fichiers d'une convention collective.

Pourquoi : l'archive complète contient environ 500 000 petits fichiers XML.
Tout extraire sous Windows est très lent. On lit donc l'archive une seule fois
et on ne garde que les fichiers qui concernent la convention choisie.

Utilisation :
    python src/extraire_convention.py --idcc 1486

Résultat : data/conventions/<idcc>/... (même arborescence que dans l'archive)
"""

import argparse
import re
import tarfile
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
ARCHIVE_PAR_DEFAUT = RACINE / "data" / "raw" / "Freemium_kali_global_20261108-140000.tar.gz"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--idcc", required=True, help="Numéro IDCC, par exemple 1486 pour Syntec")
    parser.add_argument("--archive", type=Path, default=ARCHIVE_PAR_DEFAUT)
    args = parser.parse_args()

    sortie = RACINE / "data" / "conventions" / args.idcc
    sortie.mkdir(parents=True, exist_ok=True)

    marque_conteneur = f"<NUM>{args.idcc}</NUM>".encode()
    ids_conteneurs: set[bytes] = set()  # ex. b"KALICONT000005635173"
    ids_textes: set[bytes] = set()  # ex. b"KALITEXT000044253019"
    compteur = {"conteneur": 0, "texte": 0, "section_ta": 0, "article": 0}
    vus = 0
    debut = time.time()

    with tarfile.open(args.archive, "r:gz") as archive:
        for membre in archive:
            if not membre.isfile() or not membre.name.endswith(".xml"):
                continue
            vus += 1
            if vus % 50_000 == 0:
                print(f"  {vus} fichiers lus ({time.time() - debut:.0f} s)")

            # Type de fichier : kali/global/<type>/...
            morceaux = membre.name.split("/")
            type_fichier = morceaux[2]
            contenu = archive.extractfile(membre).read()

            garder = False
            if type_fichier == "conteneur":
                if marque_conteneur in contenu:
                    garder = True
                    ids_conteneurs.add(re.search(rb"<ID>(KALICONT\d+)</ID>", contenu).group(1))
                    ids_textes.update(re.findall(rb'idtxt="(KALITEXT\d+)"', contenu))
            else:
                if not ids_conteneurs:
                    # Les conteneurs doivent être lus en premier, sinon on ne sait pas quoi garder.
                    raise RuntimeError(f"Fichier {membre.name} lu avant tout conteneur {args.idcc}.")
                # Un article ou une section cite son conteneur ; un texte, son propre identifiant.
                ids_cites = set(re.findall(rb"KALI(?:CONT|TEXT)\d{12}", contenu))
                if ids_cites & ids_conteneurs or ids_cites & ids_textes:
                    garder = True

            if garder:
                compteur[type_fichier] += 1
                cible = sortie / Path(*morceaux[2:])
                cible.parent.mkdir(parents=True, exist_ok=True)
                cible.write_bytes(contenu)

    print(f"Terminé en {time.time() - debut:.0f} s. {vus} fichiers XML lus.")
    print(f"Conteneurs trouvés : {sorted(i.decode() for i in ids_conteneurs)}")
    print(f"Textes listés dans le(s) conteneur(s) : {len(ids_textes)}")
    for type_fichier, n in compteur.items():
        print(f"  {type_fichier:<11} gardés : {n}")


if __name__ == "__main__":
    main()
