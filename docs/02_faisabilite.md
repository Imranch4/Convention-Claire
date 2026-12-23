# Étape 2 : la faisabilité

Question : **peut-on construire l'outil avec des données gratuites, officielles,
propres et à jour ?** Réponse courte : **oui pour Syntec**, avec quelques règles
de nettoyage à appliquer à l'étape 6.

Tous les chiffres ci-dessous ont été mesurés le 23/12/2026 par
`src/extraire_convention.py` et `src/analyser_convention.py`.

## 1. La source choisie : la base KALI de la DILA

| | Base KALI (fichiers) | API Légifrance |
|---|---|---|
| Accès | téléchargement direct, sans compte | compte sur le portail PISTE + clés d'accès |
| Contenu | toutes les conventions, avec l'historique des versions | les mêmes textes, interrogés un par un |
| Pour un débutant | plus simple : on télécharge une fois, on travaille hors ligne | plus complexe : authentification, limites d'appels |

**Choix : la base KALI.** Elle suffit, elle ne demande ni compte ni clé.
L'API Légifrance n'est pas nécessaire pour la version 1 (ses limites d'appels
n'ont donc pas été vérifiées).

- Page officielle : <https://www.data.gouv.fr/datasets/kali-conventions-collectives-nationales>
- Serveur de téléchargement : <https://echanges.dila.gouv.fr/OPENDATA/KALI/>
- Fichier utilisé : `Freemium_kali_global_20261108-140000.tar.gz` (stock complet
  du 08/11/2026, 184 Mo, 507 416 fichiers XML).
- La DILA publie ensuite **un petit fichier de mises à jour presque chaque jour
  ouvré** (`KALI_AAAAMMJJ-….tar.gz`). Il faudra décider à l'étape 6 si on les
  applique ou si on affiche simplement la date du stock.

## 2. La licence

- La fiche officielle de la DILA indique la **Licence Ouverte v2.0** : réutilisation
  gratuite, y compris pour un usage public.
- La page data.gouv.fr affiche « Licence Ouverte / Open Licence » (version 1).
  Les deux versions demandent la même chose pour notre usage : **citer la source**.
- **Obligations** à respecter dans la démo et le README :
  - mentionner la paternité des données : **DILA** ;
  - donner l'adresse de téléchargement ;
  - donner le nom du fichier et sa date.
- La DILA demande d'utiliser **le dernier stock** pour une première intégration :
  c'est le cas (stock du 08/11/2026).

Différence avec Réno-Prix : ici, aucune donnée personnelle dans la source.
Ce sont des textes publics.

## 3. Syntec dans la base

- Conteneur Syntec : `KALICONT000005635173`, IDCC 1486, état « en vigueur étendue ».
- Il regroupe **219 textes** : 2 textes de base, des textes attachés (annexes,
  accords, avenants), des textes sur les salaires et des arrêtés d'extension.
- **Les deux textes de base :**
  - convention du 15/12/1987 : **abrogée** depuis le 01/05/2023, aucun de ses
    articles n'est en vigueur ;
  - convention du 16/07/2021 (avenant n° 46) : **en vigueur depuis le 01/05/2023**,
    80 articles en vigueur.

Fichiers extraits pour Syntec : 1 conteneur, 438 fichiers de textes (219 × 2),
868 sections, **1 956 articles**.

## 4. Les dates et l'état des articles

Chaque article indique son **état** et ses **dates de début et de fin**.

| État | Sens | Articles |
|---|---|---|
| VIGUEUR_ETEN | en vigueur et **étendu** : s'applique à toutes les entreprises du secteur | 982 |
| ABROGE | supprimé | 475 |
| REMPLACE | remplacé par une nouvelle version | 205 |
| PERIME | dépassé (souvent un texte limité dans le temps) | 112 |
| VIGUEUR_NON_ETEN | en vigueur mais **non étendu** : ne s'applique qu'à certaines entreprises | 107 |
| VIGUEUR | en vigueur | 45 |
| MODIFIE | modifié | 30 |

**Règle « en vigueur » retenue** (à coder à l'étape 6), on garde un article seulement si :

1. son état commence par VIGUEUR ;
2. **le texte** qui le contient est lui aussi en vigueur ;
3. sa date de fin n'est pas passée.

Avec cette règle : **1 129 articles gardés** sur 1 134 marqués en vigueur.
5 sont écartés : 3 appartiennent à un autre conteneur (un accord commun à
plusieurs secteurs qui cite Syntec), 1 est dans un texte abrogé, et 1 a une date
de fin passée (10/02/2015) alors qu'il est marqué en vigueur.
Il faut donc bien croiser les deux états : on ne peut pas se fier uniquement à
l'état de l'article.

> ⚠️ Point juridique important : un article **non étendu** ne s'applique pas à
> toutes les entreprises. L'outil devra l'indiquer clairement dans sa réponse.

## 5. La qualité du texte (articles en vigueur)

| Mesure | Résultat | Conséquence |
|---|---|---|
| Format | XML, contenu en HTML simple | facile à transformer en texte |
| Longueur médiane | 786 caractères | taille adaptée à la recherche |
| Articles vides | 16 | à écarter |
| Moins de 100 caractères | 25 | à examiner à l'étape 6 |
| Plus de 8 000 caractères (max 40 925) | 23 | à découper en morceaux |
| Avec un tableau | 57 | tableaux à convertir en texte lisible (grilles de salaires, classifications) |
| Sans numéro d'article | 256 | il faudra citer le titre du texte et de la section |
| Même numéro en double dans un texte | 18 cas | à examiner à l'étape 6 |

Les articles en vigueur viennent surtout d'**accords** et d'**avenants**, pas
seulement de la convention de base. C'est normal : beaucoup de règles (durée du
travail, complémentaire santé, télétravail, formation…) sont dans des accords
attachés.

## 6. Le lien vers Légifrance

Chaque article a un identifiant (ex. `KALIARTI000047513810`). Le lien prévu est :
`https://www.legifrance.gouv.fr/conv_coll/id/KALIARTI000047513810`

Légifrance bloque les programmes (réponse 403, « accès refusé »), donc le lien
a été **vérifié à la main dans un navigateur le 23/12/2026** : il affiche bien
l'article 7 « Conditions d'adhésion à l'avenant », en vigueur étendu.

## 7. Conclusion

| Question | Réponse |
|---|---|
| Données gratuites et officielles ? | Oui (DILA, Licence Ouverte) |
| Droit de les afficher dans une démo publique ? | Oui, en citant la DILA, l'adresse, le fichier et sa date |
| Texte découpé par article ? | Oui, un fichier XML par article |
| Sait-on ce qui est en vigueur ? | Oui, en croisant l'état de l'article et celui de son texte |
| Qualité suffisante ? | Oui, avec un nettoyage : vides, tableaux, très longs articles |

**Le projet est faisable pour Syntec.** Les deux autres conventions (IDCC 1979 et
2216) sont dans la même base et pourront être extraites avec le même script.

## Petit lexique

| Mot | Sens simple |
|---|---|
| **DILA** | Direction de l'information légale et administrative : le service de l'État qui publie Légifrance. |
| **Stock** | Copie complète de la base à une date donnée. |
| **XML** | Format de fichier texte avec des balises, comme `<TITRE>…</TITRE>`, lisible par un programme. |
| **Conteneur** | Dans KALI, le « classeur » qui regroupe tous les textes d'une convention. |
| **Étendu** | Rendu obligatoire par le ministère du Travail pour toutes les entreprises du secteur. |
| **API** | Porte d'entrée d'un service, qu'un programme interroge pour obtenir des données. |
| **Licence Ouverte** | Licence de l'État qui autorise la réutilisation libre, à condition de citer la source. |
