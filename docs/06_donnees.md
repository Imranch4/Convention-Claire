# Étape 6 : les données

Chiffres mesurés le 24/12/2026 sur la convention Syntec (IDCC 1486).

## 1. Le chemin des données

```mermaid
flowchart LR
    A["Stock KALI<br/>08/11/2026"] --> C["extraire_convention.py<br/>Syntec seulement"]
    B["30 mises à jour<br/>quotidiennes"] --> C
    C --> D["nettoyage.py<br/>règle des dates, texte propre"]
    D --> E["découpage<br/>morceaux ≤ 3 000 caractères"]
    E --> F["bge-m3 (Ollama)<br/>1 vecteur par morceau"]
    F --> G[("PostgreSQL<br/>+ pgvector")]
```

| Fichier | Rôle |
|---|---|
| [src/extraire_convention.py](../src/extraire_convention.py) | Lit le stock puis les mises à jour, garde seulement la convention, écrit `source.json`. |
| [src/nettoyage.py](../src/nettoyage.py) | Règle « s'applique aujourd'hui », HTML et tableaux en texte, sections, découpage. |
| [src/charger_base.py](../src/charger_base.py) | Assemble tout, calcule les vecteurs, remplit la base (option `--simulation`). |
| [sql/01_schema.sql](../sql/01_schema.sql) | Le plan des tables, appliqué au premier démarrage de la base. |
| [docker-compose.yml](../docker-compose.yml) | Lance PostgreSQL + pgvector (image `pgvector/pgvector:1.0.0-pg18`). |
| [tests/test_nettoyage.py](../tests/test_nettoyage.py) | 22 tests automatiques. |

## 2. Les mises à jour quotidiennes (fait, alors que c'était « souhaitable »)

Le stock date du 08/11/2026. La DILA a publié **30 mises à jour** jusqu'au
23/12/2026 (15 Mo en tout). Elles sont appliquées dans l'ordre des dates : un
fichier plus récent remplace l'ancien, et les fichiers listés dans
`liste_suppression_kali.dat` sont supprimés.

Effet sur Syntec : **222 textes** au lieu de 219, **2 007 articles** au lieu de
1 956. **Données à jour au 23/12/2026.**

## 3. La règle « s'applique aujourd'hui » a été corrigée

À l'étape 2, on gardait un article si son **état** était « VIGUEUR… ». Avec les
mises à jour, un piège est apparu :

> **106 articles de la complémentaire santé** sont marqués « ABROGE », mais leur
> date de fin est le **01/01/2027**. Ils s'appliquent donc encore jusqu'au
> 31/12/2026. Le nouvel accord du 27 mai 2026 les remplace à partir du
> 01/01/2027.

Avec l'ancienne règle, l'assistant n'aurait trouvé **aucune règle en vigueur**
sur la complémentaire santé pendant les derniers jours de 2026.

**Nouvelle règle** (codée dans `raison_exclusion`) : on garde un article si

1. sa date de début est arrivée et sa date de fin n'est pas encore arrivée ;
2. pareil pour son texte ;
3. un état autre que « VIGUEUR… » n'est accepté qu'avec une date de fin future
   (abrogation prévue) ;
4. son contenu n'est pas vide.

Conséquence : **il faut recharger la base régulièrement**. Le 01/01/2027, les
100 articles abrogés à cette date sortiront de la base et les 50 articles du
nouvel accord y entreront, à condition de relancer `charger_base.py`. La date
des données est enregistrée dans la table `source` pour être affichée.

## 4. Le résultat du nettoyage

| | Articles |
|---|---|
| Articles lus | 2 007 |
| **Gardés** | **1 114** |
| Écartés : abrogés (date passée) | 475 |
| Écartés : remplacés | 205 |
| Écartés : périmés | 112 |
| Écartés : pas encore applicables (début le 01/01/2027) | 50 |
| Écartés : modifiés | 30 |
| Écartés : contenu vide | 16 |
| Écartés : appartiennent à un autre conteneur | 3 |
| Écartés : « VIGUEUR » mais date de fin passée (2015) | 1 |
| Écartés : texte abrogé | 1 |

Parmi les 1 114 articles gardés :

| | Articles |
|---|---|
| Étendus (s'appliquent à toutes les entreprises du secteur) | 864 |
| **Non étendus** (seulement les entreprises adhérentes d'une organisation signataire) | 104 |
| Inconnu ou sans objet | 146 |
| Avec une date de fin prévue (01/01/2027) | 100 |
| Sans numéro d'article | 256 |

« Inconnu ou sans objet » regroupe deux cas :
- les **arrêtés d'extension** et **lettres d'adhésion** (état « VIGUEUR » simple) :
  ce sont des textes administratifs ;
- les articles **abrogés au 01/01/2027** : KALI ne dit plus s'ils étaient étendus.
  L'assistant devra dire « à vérifier sur Légifrance ».

**Numéros en double** (17 cas) : ce ne sont pas des erreurs. Dans certains
accords, la numérotation recommence à chaque chapitre ou annexe (« article 1er »
du chapitre I, « article 1er » du chapitre II…). C'est pour ça que chaque
article garde le **chemin de ses sections**, pour être cité sans ambiguïté.

## 5. Le découpage

- Un **morceau** fait au plus 3 000 caractères de texte. On coupe entre deux
  paragraphes, sinon entre deux phrases.
- Chaque morceau commence par un **en-tête** : titre du texte > sections >
  numéro et titre de l'article. Sans lui, un morceau du milieu d'un article
  perdrait son contexte.
- Résultat : **1 331 morceaux**. 124 articles sont coupés en plusieurs morceaux,
  les 990 autres tiennent en un seul.

## 6. La base de données

Trois tables :

| Table | Contenu |
|---|---|
| `articles` | Un article qui s'applique aujourd'hui : numéro, titres, état, étendu (oui / non / inconnu), dates, lien Légifrance, texte propre. |
| `morceaux` | Le texte à chercher, ses **mots-clés** (calculés par PostgreSQL) et son **vecteur** (1 024 nombres). |
| `source` | D'où viennent les données : DILA, adresse, noms des fichiers, date des données. |

Deux **index** accélèrent la recherche : un index GIN pour les mots-clés, un
index HNSW pour les vecteurs.

**Chargement** : 1 114 articles et 1 331 morceaux. Le calcul des vecteurs a pris
**2 023 secondes (environ 34 minutes)** sur le processeur, sans carte graphique.

**Vérifications faites après le chargement** :

| Contrôle | Résultat |
|---|---|
| Morceaux sans vecteur | 0 |
| Taille des vecteurs | 1 024 pour tous |
| Articles sans morceau | 0 |
| Articles qui ne s'appliquent pas le 24/12/2026 | 0 |
| Source enregistrée | DILA, données au 23/12/2026, 31 fichiers |

**Premier essai** (une seule question, ce n'est pas encore une évaluation) :
pour « Quelle est la durée du préavis de démission d'un cadre ? », la recherche
par le sens classe en premier l'**article 4.2 « Durée du préavis »** de la
convention de 2021 (Titre 4, Rupture du contrat de travail). La recherche par
mots-clés « préavis démission » ne le met pas dans ses 3 premiers résultats. La
comparaison complète viendra aux étapes 7 et 9.

La recherche par mots-clés utilise une configuration **française sans accents** :
« Les préavis de démission des cadres » devient `preav`, `demiss`, `cadr`. Ainsi,
« preavis » (sans accent) trouve aussi « préavis ».

## 7. Comment tout relancer

```powershell
docker compose up -d
.venv\Scripts\python.exe src\extraire_convention.py --idcc 1486
.venv\Scripts\python.exe src\charger_base.py --idcc 1486
.venv\Scripts\python.exe -m pytest
```

Avant, il faut avoir téléchargé dans `data/raw/` le stock KALI et, dans
`data/raw/maj/`, les mises à jour (adresse : <https://echanges.dila.gouv.fr/OPENDATA/KALI/>).
Ollama doit être lancé pour les vecteurs.

## Petit lexique

| Mot | Sens simple |
|---|---|
| **Mise à jour quotidienne** | Petit fichier publié par la DILA presque chaque jour ouvré, avec ce qui a changé. |
| **Abrogation prévue** | Un article est déjà marqué « abrogé », mais il ne disparaît qu'à une date future. |
| **Morceau** | Une partie d'un article, assez petite pour être cherchée précisément. |
| **En-tête** | Les titres ajoutés au début d'un morceau pour garder son contexte. |
| **Index** | Une « table des matières » qui permet à la base de trouver vite. |
| **Volume Docker** | L'endroit du disque où Docker garde les données de la base, même quand on l'arrête. |
