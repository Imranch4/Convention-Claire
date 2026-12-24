"""
Tests du nettoyage (src/nettoyage.py).

Lancer : .venv\\Scripts\\python.exe -m pytest
Les tests « sur les vraies données » sont sautés si data/conventions/1486 n'existe pas
(par exemple sur GitHub Actions, où les données ne sont pas envoyées).
"""

import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "src"))

from nettoyage import (Article, Texte, chemin_sections, decouper, en_tete,  # noqa: E402
                       html_vers_texte, raison_exclusion)

AUJOURDHUI = date(2026, 12, 24)
FIN = date(2999, 1, 1)


def contenu(html: str) -> ET.Element:
    return ET.fromstring(f"<CONTENU>{html}</CONTENU>")


# ---------------- HTML vers texte ----------------

def test_retours_a_la_ligne_et_paragraphes():
    texte = html_vers_texte(contenu("<p>Ligne 1<br/>Ligne 2</p><p>Paragraphe 2</p>"))
    # <br/> : retour à la ligne ; deux paragraphes : séparés par une ligne vide
    assert texte == "Ligne 1\nLigne 2\n\nParagraphe 2"


def test_espaces_et_entites():
    texte = html_vers_texte(contenu("<p>  Préavis&#160;:   1   mois &amp; plus </p>"))
    assert texte == "Préavis : 1 mois & plus"


def test_tableau_une_ligne_par_rangee():
    html = ("<table><tr><th>Position</th><th>Préavis</th></tr>"
            "<tr><td>ETAM</td><td>1 mois</td></tr></table>")
    assert html_vers_texte(contenu(html)) == "Position | Préavis\nETAM | 1 mois"


def test_contenu_absent():
    assert html_vers_texte(None) == ""


# ---------------- Règle « s'applique aujourd'hui » ----------------

TEXTE_OK = Texte(id="T1", titre="Accord test", nature="Accord", etat="VIGUEUR_ETEN",
                 date_debut=date(2020, 1, 1), date_fin=FIN)


def article(**champs) -> Article:
    base = Article(id="KALIARTI000000000001", idcc="1486", num="1", titre="", texte_id="T1",
                   etat="VIGUEUR_ETEN", date_debut=date(2020, 1, 1), date_fin=FIN,
                   contenu="Un texte.")
    return replace(base, **champs)


def test_article_en_vigueur_garde():
    assert raison_exclusion(article(), {"T1": TEXTE_OK}, AUJOURDHUI) is None


def test_abrogation_prevue_gardee():
    # Abrogé au 01/01/2027 : s'applique encore le 24/12/2026
    a = article(etat="ABROGE", date_fin=date(2027, 1, 1))
    t = replace(TEXTE_OK, etat="ABROGE", date_fin=date(2027, 1, 1))
    assert raison_exclusion(a, {"T1": t}, AUJOURDHUI) is None


def test_article_abroge_dans_le_passe_ecarte():
    a = article(etat="ABROGE", date_fin=date(2023, 5, 1))
    assert raison_exclusion(a, {"T1": TEXTE_OK}, AUJOURDHUI) == "article ABROGE"


def test_article_abroge_sans_date_ecarte():
    a = article(etat="ABROGE")
    assert raison_exclusion(a, {"T1": TEXTE_OK}, AUJOURDHUI) == "article ABROGE sans date de fin"


def test_article_futur_ecarte():
    a = article(date_debut=date(2027, 1, 1))
    assert raison_exclusion(a, {"T1": TEXTE_OK}, AUJOURDHUI) == "article pas encore applicable"


def test_vigueur_avec_fin_passee_ecarte():
    a = article(date_fin=date(2015, 2, 10))
    assert raison_exclusion(a, {"T1": TEXTE_OK}, AUJOURDHUI) == "article : date de fin passée"


def test_texte_abroge_ecarte():
    t = replace(TEXTE_OK, etat="ABROGE", date_fin=date(2023, 5, 1))
    assert raison_exclusion(article(), {"T1": t}, AUJOURDHUI) == "texte ABROGE"


def test_texte_absent_ecarte():
    assert raison_exclusion(article(), {}, AUJOURDHUI) == "texte absent de la convention"


def test_contenu_vide_ecarte():
    assert raison_exclusion(article(contenu=""), {"T1": TEXTE_OK}, AUJOURDHUI) == "contenu vide"


def test_etendu_trois_valeurs():
    assert article(etat="VIGUEUR_ETEN").etendu is True
    assert article(etat="VIGUEUR_NON_ETEN").etendu is False
    assert article(etat="VIGUEUR").etendu is None
    assert article(etat="ABROGE").etendu is None


def test_lien_legifrance():
    assert article().url == "https://www.legifrance.gouv.fr/conv_coll/id/KALIARTI000000000001"


# ---------------- Sections et en-tête ----------------

def test_chemin_sections_du_general_au_precis():
    article_vers_section = {"A1": "S2"}
    sections = {"S1": ("Titre Ier", None), "S2": ("Chapitre 2", "S1")}
    assert chemin_sections("A1", article_vers_section, sections) == "Titre Ier > Chapitre 2"


def test_chemin_sections_sans_boucle_infinie():
    sections = {"S1": ("A", "S2"), "S2": ("B", "S1")}
    assert chemin_sections("A1", {"A1": "S1"}, sections) == "B > A"


def test_en_tete():
    a = article(num="7", titre="Préavis", texte_titre="Convention 2021", sections="Titre II")
    assert en_tete(a) == "Convention 2021 > Titre II > Article 7 : Préavis"


# ---------------- Découpage ----------------

def test_texte_court_un_seul_morceau():
    assert decouper("Court.", 3000) == ["Court."]


def test_texte_long_decoupe_sans_rien_perdre():
    paragraphes = [f"Paragraphe {i}. " + "mot " * 60 for i in range(40)]
    texte = "\n".join(paragraphes)
    morceaux = decouper(texte, 1000)
    assert len(morceaux) > 1
    assert all(len(m) <= 1000 for m in morceaux)
    assert re.sub(r"\s+", "", "".join(morceaux)) == re.sub(r"\s+", "", texte)


def test_paragraphe_geant_coupe_entre_phrases():
    texte = " ".join(f"Phrase numéro {i}." for i in range(300))
    morceaux = decouper(texte, 500)
    assert all(len(m) <= 500 for m in morceaux)
    assert all(m.endswith(".") for m in morceaux)


# ---------------- Sur les vraies données (si présentes) ----------------

DOSSIER_SYNTEC = RACINE / "data" / "conventions" / "1486"


@pytest.mark.skipif(not DOSSIER_SYNTEC.exists(), reason="données Syntec absentes")
def test_vraies_donnees_syntec():
    from charger_base import preparer
    gardes, _, source = preparer("1486", AUJOURDHUI)
    assert len(gardes) > 1000
    assert source["producteur"] == "DILA"
    for a in gardes:
        assert a.date_debut <= AUJOURDHUI < a.date_fin, a.id
        assert a.contenu.strip(), a.id
        assert re.fullmatch(r"https://www\.legifrance\.gouv\.fr/conv_coll/id/KALIARTI\d{12}", a.url), a.id
        assert a.texte_titre, a.id
    assert len({a.id for a in gardes}) == len(gardes)  # aucun article en double
