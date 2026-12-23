"""
Étape 2 (faisabilité) : mesure la qualité des articles d'une convention extraite.

Utilisation :
    python src/analyser_convention.py --idcc 1486

Lit data/conventions/<idcc>/article/**.xml et affiche :
- le nombre d'articles par état (en vigueur, abrogé, remplacé...) ;
- les dates de début et de fin ;
- les textes d'où viennent les articles en vigueur ;
- la qualité du contenu (vide, très court, tableaux, balises HTML).
"""

import argparse
import html
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def texte_brut(element) -> str:
    """Transforme le contenu HTML d'un article en texte simple."""
    if element is None:
        return ""
    brut = ET.tostring(element, encoding="unicode", method="xml")
    brut = re.sub(r"<br\s*/?>", "\n", brut)
    brut = re.sub(r"<[^>]+>", " ", brut)
    brut = html.unescape(brut)
    return re.sub(r"[ \t]+", " ", brut).strip()


def lire_article(chemin: Path) -> dict:
    racine = ET.parse(chemin).getroot()
    meta = racine.find("META/META_SPEC/META_ARTICLE")
    texte = racine.find("CONTEXTE/TEXTE")
    titre_txt = texte.find("TITRE_TXT") if texte is not None else None
    contenu = racine.find("BLOC_TEXTUEL/CONTENU")
    return {
        "id": racine.findtext("META/META_COMMUN/ID"),
        "num": (meta.findtext("NUM") or "").strip(),
        "etat": (meta.findtext("ETAT") or "").strip() or "(vide)",
        "debut": meta.findtext("DATE_DEBUT"),
        "fin": meta.findtext("DATE_FIN"),
        "texte_id": texte.get("cid") if texte is not None else None,
        "texte_nature": texte.get("nature") if texte is not None else None,
        "texte_titre": (titre_txt.get("c_titre_court") if titre_txt is not None else "") or "",
        "a_tableau": contenu is not None and contenu.find(".//table") is not None,
        "contenu": texte_brut(contenu),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--idcc", required=True)
    args = parser.parse_args()

    dossier = RACINE / "data" / "conventions" / args.idcc / "article"
    articles = [lire_article(p) for p in dossier.rglob("*.xml")]
    print(f"Articles lus : {len(articles)}\n")

    print("== États (tous les articles) ==")
    for etat, n in Counter(a["etat"] for a in articles).most_common():
        print(f"  {etat:<20} {n}")

    vigueur = [a for a in articles if a["etat"].startswith("VIGUEUR")]
    print(f"\n== Articles en vigueur : {len(vigueur)} ==")
    print("  Date de fin :", Counter("2999-01-01 (pas de fin)" if a["fin"] == "2999-01-01" else a["fin"] for a in vigueur).most_common(5))
    print("  Plus ancienne date de début :", min(a["debut"] for a in vigueur))
    print("  Plus récente date de début  :", max(a["debut"] for a in vigueur))
    debut_futur = [a for a in vigueur if a["debut"] > "2026-12-23"]
    print(f"  Date de début dans le futur (pas encore applicable) : {len(debut_futur)}")

    print("\n  Nature des textes d'origine :")
    for nature, n in Counter(a["texte_nature"] for a in vigueur).most_common():
        print(f"    {str(nature):<40} {n}")

    print("\n  Les 12 textes qui fournissent le plus d'articles en vigueur :")
    for (tid, titre), n in Counter((a["texte_id"], a["texte_titre"][:95]) for a in vigueur).most_common(12):
        print(f"    {n:>4}  {tid}  {titre}")

    print("\n== Qualité du contenu (articles en vigueur) ==")
    longueurs = sorted(len(a["contenu"]) for a in vigueur)
    print(f"  Vides : {sum(1 for l in longueurs if l == 0)}")
    print(f"  Moins de 100 caractères : {sum(1 for l in longueurs if 0 < l < 100)}")
    print(f"  Longueur médiane : {longueurs[len(longueurs) // 2]} caractères ; max : {longueurs[-1]}")
    print(f"  Plus de 8 000 caractères (à découper) : {sum(1 for l in longueurs if l > 8000)}")
    print(f"  Contenant un tableau : {sum(1 for a in vigueur if a['a_tableau'])}")
    sans_num = [a for a in vigueur if not a["num"]]
    print(f"  Sans numéro d'article : {len(sans_num)}")
    doublons = Counter((a["texte_id"], a["num"]) for a in vigueur if a["num"])
    print(f"  Même numéro deux fois en vigueur dans un même texte : {sum(1 for n in doublons.values() if n > 1)}")

    print("\n== Exemple d'article en vigueur ==")
    exemple = next(a for a in vigueur if a["texte_id"] == "KALITEXT000044253019" and 300 < len(a["contenu"]) < 1500)
    print(f"  {exemple['id']} | article {exemple['num']} | {exemple['etat']} | {exemple['debut']} -> {exemple['fin']}")
    print("  " + exemple["contenu"][:700].replace("\n", "\n  "))


if __name__ == "__main__":
    main()
