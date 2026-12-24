"""
Nettoyage des articles d'une convention extraite de KALI.

Ce module ne touche pas à la base de données : il lit les fichiers XML et
renvoie des articles propres, prêts à être découpés et chargés.
Il est testé par tests/test_nettoyage.py.

Règle « s'applique aujourd'hui » (étape 2, corrigée à l'étape 6) :
on garde un article seulement si
  1. sa date de début est arrivée et sa date de fin n'est pas encore arrivée ;
  2. pareil pour le texte qui le contient ;
  3. un article ou un texte qui n'est pas « VIGUEUR… » n'est gardé que s'il a
     une date de fin future : c'est une abrogation prévue (ex. articles
     « ABROGE » le 01/01/2027, qui s'appliquent encore jusqu'au 31/12/2026) ;
  4. son contenu n'est pas vide.
Pourquoi les dates d'abord : à l'étape 6, 106 articles de la complémentaire
santé étaient marqués « ABROGE » avec une fin au 01/01/2027. Ils s'appliquent
encore aujourd'hui ; se fier seulement à l'état les aurait écartés à tort.
"""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date
from pathlib import Path

URL_LEGIFRANCE = "https://www.legifrance.gouv.fr/conv_coll/id/{}"
PAS_DE_FIN = date(2999, 1, 1)


# ------------------------------------------------------------------
# Transformer le contenu HTML d'un article en texte lisible
# ------------------------------------------------------------------

def _texte_de(element: ET.Element) -> str:
    """Tout le texte d'un élément, avec un retour à la ligne pour chaque <br/>."""
    morceaux = [element.text or ""]
    for enfant in element:
        if enfant.tag == "br":
            morceaux.append("\n")
        else:
            morceaux.append(_texte_de(enfant))
        morceaux.append(enfant.tail or "")
    return "".join(morceaux)


def _tableau_vers_texte(tableau: ET.Element) -> str:
    """Un tableau devient une ligne de texte par rangée : « case | case | case »."""
    lignes = []
    for rangee in tableau.iter("tr"):
        cases = [re.sub(r"\s+", " ", _texte_de(c)).strip() for c in rangee if c.tag in ("td", "th")]
        if any(cases):
            lignes.append(" | ".join(cases))
    return "\n".join(lignes)


def html_vers_texte(contenu: ET.Element | None) -> str:
    """Transforme le bloc <CONTENU> d'un article en texte propre."""
    if contenu is None:
        return ""
    blocs: list[str] = []

    def parcourir(element: ET.Element) -> None:
        if element.text and element.text.strip():
            blocs.append(element.text)
        for enfant in element:
            if enfant.tag == "table":
                blocs.append("\n" + _tableau_vers_texte(enfant) + "\n")
            elif enfant.tag in ("p", "div", "li", "blockquote", "h1", "h2", "h3", "h4"):
                if enfant.find(".//table") is not None:
                    parcourir(enfant)  # un tableau caché dans un paragraphe
                else:
                    blocs.append("\n" + _texte_de(enfant) + "\n")
            elif enfant.tag == "br":
                blocs.append("\n")
            else:
                blocs.append(_texte_de(enfant))
            if enfant.tail and enfant.tail.strip():
                blocs.append(enfant.tail)

    parcourir(contenu)
    texte = html.unescape("".join(blocs)).replace("\xa0", " ")
    texte = re.sub(r"[ \t]+", " ", texte)
    texte = re.sub(r" *\n *", "\n", texte)
    texte = re.sub(r"\n{3,}", "\n\n", texte)
    return texte.strip()


# ------------------------------------------------------------------
# Lire les textes, les sections et les articles
# ------------------------------------------------------------------

@dataclass
class Texte:
    id: str
    titre: str
    nature: str
    etat: str
    date_debut: date
    date_fin: date


@dataclass
class Article:
    id: str
    idcc: str
    num: str
    titre: str
    texte_id: str
    etat: str
    date_debut: date
    date_fin: date
    contenu: str
    # Remplis ensuite à partir du texte et des sections
    texte_titre: str = ""
    texte_nature: str = ""
    sections: str = ""
    categorie: str = ""  # base, attache, salaires, extensions

    @property
    def etendu(self) -> bool | None:
        """
        True  : étendu, s'applique à toutes les entreprises du secteur ;
        False : non étendu, seulement aux entreprises adhérentes d'une organisation signataire ;
        None  : inconnu ou sans objet (arrêtés, adhésions, abrogation prévue).
        """
        return {"VIGUEUR_ETEN": True, "VIGUEUR_NON_ETEN": False}.get(self.etat)

    @property
    def url(self) -> str:
        return URL_LEGIFRANCE.format(self.id)


def _date(valeur: str | None) -> date:
    return date.fromisoformat((valeur or "2999-01-01").strip())


def lire_texte(chemin: Path) -> Texte:
    racine = ET.parse(chemin).getroot()
    meta = racine.find("META/META_SPEC/META_TEXTE_VERSION")
    return Texte(
        id=racine.findtext("META/META_COMMUN/ID"),
        titre=(meta.findtext("TITREFULL") or meta.findtext("TITRE") or "").strip(),
        nature=(racine.findtext("META/META_COMMUN/NATURE") or "").strip(),
        etat=(meta.findtext("ETAT") or "").strip(),
        date_debut=_date(meta.findtext("DATE_DEBUT")),
        date_fin=_date(meta.findtext("DATE_FIN")),
    )


def lire_sections(dossier_sections: Path) -> tuple[dict[str, str], dict[str, tuple[str, str | None]]]:
    """
    Renvoie deux dictionnaires :
    - article_vers_section : identifiant d'article -> identifiant de sa section ;
    - sections : identifiant de section -> (titre, identifiant de la section parente).
    """
    article_vers_section: dict[str, str] = {}
    titres: dict[str, str] = {}
    parents: dict[str, str] = {}
    for chemin in dossier_sections.rglob("*.xml"):
        racine = ET.parse(chemin).getroot()
        id_section = racine.findtext("ID")
        titres[id_section] = re.sub(r"\s+", " ", racine.findtext("TITRE_TA") or "").strip()
        for lien in racine.iter("LIEN_ART"):
            article_vers_section[lien.get("id")] = id_section
        for lien in racine.iter("LIEN_SECTION_TA"):
            parents[lien.get("id")] = id_section
    sections = {s: (titre, parents.get(s)) for s, titre in titres.items()}
    return article_vers_section, sections


CATEGORIES = {
    "Texte de base": "base",
    "Textes Attachés": "attache",
    "Textes Salaires": "salaires",
    "Textes Extensions": "extensions",
}


def lire_categories(chemin_conteneur: Path) -> dict[str, str]:
    """
    Le conteneur range ses textes en 4 rubriques. Renvoie : identifiant de texte -> catégorie
    (base, attache, salaires, extensions).
    """
    racine = ET.parse(chemin_conteneur).getroot()
    categories = {}
    for rubrique in racine.iter("TM"):
        categorie = CATEGORIES.get((rubrique.findtext("TITRE_TM") or "").strip(), "autre")
        for lien in rubrique.findall("LIEN_TXT"):
            categories[lien.get("idtxt")] = categorie
    return categories


def chemin_sections(id_article: str, article_vers_section: dict, sections: dict) -> str:
    """Le chemin des titres, du plus général au plus précis : « Titre Ier > 1. Exercice… »."""
    titres = []
    courante = article_vers_section.get(id_article)
    vues = set()
    while courante and courante in sections and courante not in vues:
        vues.add(courante)
        titre, parent = sections[courante]
        if titre:
            titres.append(titre)
        courante = parent
    return " > ".join(reversed(titres))


def lire_article(chemin: Path) -> Article:
    racine = ET.parse(chemin).getroot()
    meta = racine.find("META/META_SPEC/META_ARTICLE")
    texte = racine.find("CONTEXTE/TEXTE")
    conteneur = racine.find("CONTEXTE/CONTENEUR")
    return Article(
        id=racine.findtext("META/META_COMMUN/ID"),
        idcc=(conteneur.get("num") if conteneur is not None else "") or "",
        num=(meta.findtext("NUM") or "").strip(),
        titre=re.sub(r"\s+", " ", meta.findtext("TITRE") or "").strip(),
        texte_id=texte.get("cid") if texte is not None else "",
        etat=(meta.findtext("ETAT") or "").strip(),
        date_debut=_date(meta.findtext("DATE_DEBUT")),
        date_fin=_date(meta.findtext("DATE_FIN")),
        contenu=html_vers_texte(racine.find("BLOC_TEXTUEL/CONTENU")),
    )


def raison_exclusion(article: Article, textes: dict[str, Texte], aujourdhui: date) -> str | None:
    """Renvoie None si l'article est gardé, sinon la raison de son exclusion."""
    texte = textes.get(article.texte_id)
    if texte is None:
        return "texte absent de la convention"
    for nom, element in (("article", article), ("texte", texte)):
        en_vigueur = element.etat.startswith("VIGUEUR")
        if element.date_fin <= aujourdhui:
            return f"{nom} : date de fin passée" if en_vigueur else f"{nom} {element.etat or 'sans état'}"
        if not en_vigueur and element.date_fin == PAS_DE_FIN:
            return f"{nom} {element.etat or 'sans état'} sans date de fin"
        if element.date_debut > aujourdhui:
            return f"{nom} pas encore applicable"
    if not article.contenu:
        return "contenu vide"
    return None


# ------------------------------------------------------------------
# Découper les articles longs
# ------------------------------------------------------------------

def decouper(texte: str, taille_max: int = 3000) -> list[str]:
    """
    Découpe un texte en morceaux d'au plus `taille_max` caractères,
    en coupant entre deux paragraphes, sinon entre deux phrases.
    Un texte court donne un seul morceau.
    """
    if len(texte) <= taille_max:
        return [texte]

    # 1. Les unités : paragraphes, et phrases pour un paragraphe trop long
    unites: list[str] = []
    for paragraphe in texte.split("\n"):
        if len(paragraphe) <= taille_max:
            unites.append(paragraphe)
        else:
            phrases = re.split(r"(?<=[.;:!?])\s+", paragraphe)
            for phrase in phrases:
                # Dernier recours : une « phrase » géante est coupée net
                for i in range(0, len(phrase), taille_max):
                    unites.append(phrase[i:i + taille_max])

    # 2. On remplit chaque morceau avec des unités entières
    morceaux: list[str] = []
    courant = ""
    for unite in unites:
        candidat = f"{courant}\n{unite}" if courant else unite
        if len(candidat) <= taille_max:
            courant = candidat
        else:
            if courant.strip():
                morceaux.append(courant.strip())
            courant = unite
    if courant.strip():
        morceaux.append(courant.strip())
    return morceaux


def en_tete(article: Article) -> str:
    """L'en-tête ajouté à chaque morceau, pour qu'il garde son contexte."""
    nom = f"Article {article.num}" if article.num else "Article sans numéro"
    if article.titre:
        nom += f" : {article.titre}"
    parties = [article.texte_titre, article.sections, nom]
    return " > ".join(p for p in parties if p)
