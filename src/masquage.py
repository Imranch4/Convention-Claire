"""
Masquage des données personnelles dans une question (besoins P1 et P2).

La question est masquée AVANT d'être envoyée au modèle d'IA et à Langfuse.
Les questions ne sont jamais enregistrées dans la base.

Ce qui est remplacé par [MASQUÉ] :
- les adresses e-mail ;
- les numéros de téléphone français ;
- les numéros de sécurité sociale (13 chiffres + clé) et les IBAN ;
- les adresses postales simples (« 12 rue des Lilas ») ;
- les longues suites de chiffres (6 ou plus : matricule, numéro de dossier…) ;
- les noms de personnes repérés par des indices : « M. Dupont », « Madame Martin »,
  « Paul Durand », un mot à majuscule au milieu d'une phrase…

⚠️ Limite : le repérage des noms n'est jamais parfait. Un prénom seul en début de
phrase (« Paul est absent ») peut passer. C'est pour cela que l'interface demande
de ne pas écrire de nom (besoin P3).
"""

from __future__ import annotations

import re

MASQUE = "[MASQUÉ]"

# Mots à majuscule qui ne sont PAS des noms de personnes (vocabulaire du domaine)
MOTS_AUTORISES = {
    "syntec", "etam", "ic", "cadre", "cadres", "ingénieur", "ingénieurs", "légifrance",
    "code", "travail", "convention", "collective", "cdi", "cdd", "urssaf", "cpam", "cse",
    "rtt", "smic", "france", "dila", "kali", "idcc", "annexe", "article", "titre",
    "chapitre", "avenant", "accord", "état", "sécurité", "sociale", "pôle", "emploi",
    "monsieur", "madame", "mademoiselle", "bonjour", "merci", "est", "quel", "quelle",
    "quels", "quelles", "comment", "combien", "pourquoi", "quand", "qui", "que", "peut",
    "doit", "dans", "pour", "mon", "ma", "mes", "notre", "nos", "un", "une", "le", "la",
    "les", "si", "et", "ou", "en", "il", "elle", "ils", "elles", "je", "nous", "vous",
    "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche",
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
    "octobre", "novembre", "décembre", "noël", "pâques", "toussaint",
}

MAJ = "A-ZÀÂÄÇÉÈÊËÎÏÔÖÙÛÜŸ"
MIN = "a-zàâäçéèêëîïôöùûüÿ"
NOM = rf"[{MAJ}][{MIN}]+(?:-[{MAJ}][{MIN}]+)?"  # Dupont, Jean-Marc

MOTIFS = [
    # E-mail
    re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    # IBAN français (FR76 1234 …)
    re.compile(r"\bFR\d{2}(?:\s?[\dA-Z]{4}){5}\s?[\dA-Z]{1,3}\b", re.IGNORECASE),
    # Sécurité sociale : 1 ou 2, puis 12 chiffres, puis une clé de 2 chiffres (espaces permis)
    re.compile(r"\b[12](?:\s?\d){12}(?:\s?\d{2})?\b"),
    # Téléphone : 06 12 34 56 78, 06.12.34.56.78, +33 6 12 34 56 78
    re.compile(r"(?:\+33\s?|\b0)[1-9](?:[\s.-]?\d{2}){4}\b"),
    # Adresse : 12 rue des Lilas, 3 bis avenue Foch
    re.compile(rf"\b\d{{1,4}}(?:\s?(?:bis|ter))?,?\s(?:rue|avenue|av\.|boulevard|bd|allée|impasse|chemin|place|route)\s+(?:[\w'’-]+\s?){{1,4}}",
               re.IGNORECASE),
    # Longue suite de chiffres (matricule, numéro de dossier)
    re.compile(r"\b\d{6,}\b"),
    # Civilité + nom : M. Dupont, Mme Martin, Monsieur Jean Durand
    re.compile(rf"\b(?:M\.|Mme|Mlle|Monsieur|Madame|Mademoiselle)\s+{NOM}(?:\s+{NOM})?"),
    # Indice explicite : « s'appelle Paul », « nommé Durand », « salarié Paul »
    re.compile(rf"(?<=s'appelle\s){NOM}|(?<=nommée\s){NOM}|(?<=nommé\s){NOM}"
               rf"|(?<=salariée\s){NOM}|(?<=salarié\s){NOM}|(?<=collègue\s){NOM}"),
]


def _masquer_noms_dans_phrase(phrase: str) -> str:
    """Un mot à majuscule qui n'est pas en début de phrase, ni dans MOTS_AUTORISES, est masqué.
    Prénom + nom en début de phrase (« Paul Durand est… ») : les deux sont masqués."""
    mots = re.split(r"(\s+)", phrase)
    indices = [i for i, m in enumerate(mots) if m.strip()]
    a_masquer = set()
    for position, i in enumerate(indices):
        mot = re.sub(rf"[^\w{MAJ}{MIN}-]", "", mots[i])
        if not re.fullmatch(NOM, mot) or mot.lower() in MOTS_AUTORISES:
            continue
        if position > 0:
            a_masquer.add(i)
            # Le mot précédent est le prénom d'un nom composé de deux mots
            precedent = indices[position - 1]
            mot_prec = re.sub(rf"[^\w{MAJ}{MIN}-]", "", mots[precedent])
            if re.fullmatch(NOM, mot_prec) and mot_prec.lower() not in MOTS_AUTORISES:
                a_masquer.add(precedent)
    for i in a_masquer:
        mots[i] = re.sub(NOM, MASQUE, mots[i], count=1)
    return "".join(mots)


def masquer(texte: str) -> str:
    """Renvoie le texte avec les données personnelles remplacées par [MASQUÉ]."""
    if not texte:
        return texte
    for motif in MOTIFS:
        texte = motif.sub(MASQUE, texte)
    # Noms : phrase par phrase (une majuscule après « . ? ! » est un début de phrase)
    phrases = re.split(r"(?<=[.?!])(\s+)", texte)
    texte = "".join(_masquer_noms_dans_phrase(p) if p.strip() else p for p in phrases)
    # Plusieurs [MASQUÉ] collés n'en font qu'un
    return re.sub(rf"(?:{re.escape(MASQUE)}[\s,]*){{2,}}", MASQUE + " ", texte).strip()


def masquer_pour_langfuse(data, **_):
    """Fonction de masquage donnée à Langfuse : masque tous les textes, même imbriqués."""
    if isinstance(data, str):
        return masquer(data)
    if isinstance(data, dict):
        return {k: masquer_pour_langfuse(v) for k, v in data.items()}
    if isinstance(data, list):
        return [masquer_pour_langfuse(v) for v in data]
    return data
