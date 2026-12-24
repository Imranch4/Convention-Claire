# Étape 7 : la recherche

## 1. Les 3 recherches

Code : [src/recherche.py](../src/recherche.py). Toutes renvoient des **articles**
(si plusieurs morceaux d'un même article sont trouvés, on garde le mieux classé).

| Recherche | Comment elle marche | Ce qu'elle fait bien | Ce qu'elle fait mal |
|---|---|---|---|
| **Mots-clés** | Les mots de la question sont réduits à leur racine, sans accents ni mots vides (« démission » → `demiss`). Un morceau est trouvé s'il contient **au moins un** de ces mots ; il est mieux classé s'il en contient plusieurs, souvent et proches. | Les mots exacts du texte (« indemnité de licenciement », « télétravail »). Très rapide. | Les synonymes et le langage courant (« heures sup », « depuis chez lui »). |
| **Sens** | La question est transformée en vecteur (bge-m3), puis on cherche les morceaux aux vecteurs les plus proches (pgvector). | Les formulations différentes du texte (« prime de vacances », « durée du préavis »). | Peut ressortir un texte « du même sujet » mais pas le bon (prévoyance au lieu du maintien de salaire). |
| **Hybride** | Les deux recherches, puis fusion des classements par **Reciprocal Rank Fusion** : chaque article reçoit 1 / (60 + rang) points dans chaque liste. | Combine les deux : un article bien classé dans les deux listes passe devant. | Si les deux recherches se trompent, la fusion aussi. |

Utilisation :

```powershell
.venv\Scripts\python.exe src\recherche.py "durée du préavis d'un cadre" --type hybride
```

### Deux corrections faites pendant l'étape

- **Mots vides.** PostgreSQL transforme « les » en `le` mais ne retire pas ce `le`.
  Comme un seul mot commun suffit pour trouver un morceau, `le` faisait remonter
  presque tout. Les racines qui sont elles-mêmes des mots vides sont maintenant
  retirées de la question. Un test le vérifie.
- **Nombre de voisins.** L'index des vecteurs (HNSW) ne renvoie par défaut que
  40 voisins. Le réglage `hnsw.ef_search` est passé à 100 pour en lire 50.

## 2. Premier essai sur 10 questions

Script : [src/essai_recherche.py](../src/essai_recherche.py).

> ⚠️ Ce n'est **pas** l'évaluation. Les « bons articles » ci-dessous sont **mon
> jugement en lisant les titres**, pas des réponses vérifiées par toi. Sur
> 9 questions, les écarts ne prouvent rien. L'évaluation sérieuse (60 questions
> vérifiées) est à l'étape 9.

Dans le tableau, ✅ n = l'article visé est à la place n dans les 3 premiers résultats ; ❌ = absent des 3 premiers.

| # | Question | Article visé (par le titre) | Mots-clés | Sens | Hybride |
|---|---|---|---|---|---|
| 1 | Durée du préavis de démission d'un cadre | 4.2 Durée du préavis | ❌ | ✅ 1 | ✅ 1 |
| 2 | Durée de la période d'essai d'un ETAM | 3.4 Période d'essai | ✅ 2 | ✅ 1 | ✅ 2 |
| 3 | Jours de congé pour un mariage | 5.7 Congés pour événements familiaux | ✅ 2 | ✅ 1 | ✅ 1 |
| 4 | Calcul de l'indemnité de licenciement d'un ingénieur | 4.5 Indemnité de licenciement | ✅ 1 | ✅ 1 | ✅ 1 |
| 5 | Salaire maintenu pendant un arrêt maladie ? | 9.2 Incapacité temporaire de travail | ✅ 1 | ❌ | ✅ 1 |
| 6 | Qui peut être en forfait jours ? | incertain (accord du 22 juin 1999 ?) | ❌ | partiel | partiel |
| 7 | Travailler depuis chez lui deux jours par semaine | accord du 13/12/2022 (télétravail) | ❌ | ❌ | ❌ |
| 8 | Les heures sup sont payées combien ? | 6.2 Heures supplémentaires | ❌ | partiel (avenant qui modifie le 6.2) | ✅ 3 |
| 9 | Y a-t-il une prime de vacances ? | 7.3 Prime de vacances | ❌ | ✅ 1 | ✅ 1 |
| 10 | Salaire minimum d'un cadre position 2.1 | la grille de salaires actuelle | ❌ | ❌ | ❌ (grilles de 2011 et 2013) |

**Temps** : mots-clés 0,01 à 0,02 s ; sens et hybride environ 2,2 s, presque
tout pour calculer le vecteur de la question sur le processeur.

**Ce que l'essai suggère** (à confirmer à l'étape 9) : l'hybride rattrape les
erreurs de chaque recherche seule (questions 1, 5, 8, 9).

## 3. Trois problèmes repérés pour l'étape 8

1. **Le langage courant** (question 7). Avec le mot « télétravail », les deux
   recherches trouvent l'accord du 13/12/2022 ; avec « travailler depuis chez
   lui », aucune. Piste : demander au modèle de **reformuler la question avec les
   mots du droit** avant de chercher.
2. **Les articles « Modification de l'article… »** des avenants (questions 1, 3,
   4, 5, 8). Ils sont en vigueur, mais leur contenu est déjà intégré dans
   l'article de la convention. Ils prennent des places dans les résultats et
   peuvent embrouiller la réponse. Piste : les classer après l'article qu'ils modifient.
3. **Les grilles de salaires** (question 10). KALI garde **20 textes de salaires
   « en vigueur »**, de 2001 à 2025 (78 articles) : les anciennes grilles ne sont
   pas abrogées, mais les plus récentes les remplacent dans les faits. L'outil
   risque de citer une grille de 2011. Pistes : afficher la date du texte et
   toujours prévenir, ou ne répondre qu'avec le texte de salaires le plus récent,
   ou mettre les salaires hors du champ de la V1. **Décision à prendre avec toi à
   l'étape 8.**

## 4. Les tests

[tests/test_recherche.py](../tests/test_recherche.py) : fusion RRF (4 tests sans base)
et 4 tests sur la vraie base (sautés si PostgreSQL ou Ollama ne répondent pas).
Avec les tests de l'étape 6 : **30 tests, tous passent**.

## Petit lexique

| Mot | Sens simple |
|---|---|
| **Racine** | La partie commune d'un mot et de ses variantes : `demiss` pour démission, démissionner… |
| **Mots vides** | Les petits mots trop fréquents pour aider à chercher : le, de, des… |
| **Classement** | L'ordre des résultats, du plus pertinent au moins pertinent. |
| **Rang** | La place d'un résultat dans le classement (1er, 2e…). |
| **Reformuler** | Réécrire la question avec d'autres mots, ici ceux du texte juridique. |
