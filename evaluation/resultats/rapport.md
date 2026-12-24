# Résultats de l'évaluation

> Fichier créé par `src/evaluer.py rapport`. Ne pas modifier à la main.

## Les 3 recherches (45 questions avec réponse)

Essai du 2026-12-24T13:28:04

| | Mots-clés | Sens | Hybride |
|---|---|---|---|
| Bon article en 1re place | 15/45 (33 %) | 26/45 (58 %) | 27/45 (60 %) |
| Bon article dans les 3 premiers | 27/45 (60 %) | 39/45 (87 %) | 32/45 (71 %) |
| Bon article dans les 5 premiers | 29/45 (64 %) | 42/45 (93 %) | 36/45 (80 %) |
| Score MRR (1 = toujours 1er) | 0.46 | 0.73 | 0.69 |
| Temps médian | 0.03 s | 2.21 s | 2.25 s |

Questions où l'hybride ne trouve pas le bon article dans les 5 premiers : Q06, Q08, Q28, Q33, Q37, Q38, Q39, Q42, Q43

## Les 3 recherches, version démo en ligne (sans base) (45 questions avec réponse)

> démo en ligne : fichiers en mémoire, mots-clés classés par BM25

Essai du 2026-12-24T17:14:22

| | Mots-clés | Sens | Hybride |
|---|---|---|---|
| Bon article en 1re place | 30/45 (67 %) | 26/45 (58 %) | 36/45 (80 %) |
| Bon article dans les 3 premiers | 41/45 (91 %) | 39/45 (87 %) | 43/45 (96 %) |
| Bon article dans les 5 premiers | 41/45 (91 %) | 42/45 (93 %) | 43/45 (96 %) |
| Score MRR (1 = toujours 1er) | 0.78 | 0.73 | 0.87 |
| Temps médian | 0.01 s | 2.22 s | 2.22 s |

Questions où l'hybride ne trouve pas le bon article dans les 5 premiers : Q18, Q38

## Assistant version 1 : groq (openai/gpt-oss-120b), recherche hybride

> arrêté volontairement après la découverte du défaut corrigé en version 2

Essai du 2026-12-24T13:28:17, 25 questions

| Mesure | Résultat |
|---|---|
| Bon article parmi les 5 lus par l'assistant | 23/25 (92 %) |
| Bon article **cité** dans la réponse | 17/25 (68 %) |
| Élément attendu présent (ex. « 3 mois ») | 17/25 (68 %) |
| **Réponse juste** (bon article cité + élément présent) | 17/25 (68 %) |
| Refus alors que la réponse existe | 7/25 (28 %) |
| **Bons refus** (question sans réponse) | – |
| Refus avec le bon motif | – |
| Temps par question (médiane / maximum) | 8.5 s / 10.5 s |
| Jetons par question (moyenne) | 3700 |
| Appels au modèle par question (moyenne) | 2.7 |
| Coût | 0 € (offre gratuite de Groq) |

Questions à relire : Q05, Q08, Q11, Q14, Q18, Q19, Q22, Q25

## Assistant version 2 : groq (openai/gpt-oss-120b), recherche hybride

Essai du 2026-12-24T13:41:11, 9 questions

| Mesure | Résultat |
|---|---|
| Bon article parmi les 5 lus par l'assistant | 8/9 (89 %) |
| Bon article **cité** dans la réponse | 8/9 (89 %) |
| Élément attendu présent (ex. « 3 mois ») | 8/9 (89 %) |
| **Réponse juste** (bon article cité + élément présent) | 8/9 (89 %) |
| Refus alors que la réponse existe | 1/9 (11 %) |
| **Bons refus** (question sans réponse) | – |
| Refus avec le bon motif | – |
| Temps par question (médiane / maximum) | 8.7 s / 17.0 s |
| Jetons par question (moyenne) | 5623 |
| Appels au modèle par question (moyenne) | 2.9 |
| Coût | 0 € (offre gratuite de Groq) |

Questions à relire : Q08

## Assistant version 2 : ollama (qwen2.5:7b), recherche hybride

Essai du 2026-12-24T13:45:57, 60 questions

| Mesure | Résultat |
|---|---|
| Bon article parmi les 5 lus par l'assistant | 28/45 (62 %) |
| Bon article **cité** dans la réponse | 17/45 (38 %) |
| Élément attendu présent (ex. « 3 mois ») | 21/45 (47 %) |
| **Réponse juste** (bon article cité + élément présent) | 16/45 (36 %) |
| Refus alors que la réponse existe | 20/45 (44 %) |
| **Bons refus** (question sans réponse) | 15/15 (100 %) |
| Refus avec le bon motif | 12/15 (80 %) |
| Temps par question (médiane / maximum) | 209.4 s / 370.9 s |
| Jetons par question (moyenne) | 3946 |
| Appels au modèle par question (moyenne) | 2.2 |
| Coût | 0 € (modèle local) |

Questions à relire : Q06, Q07, Q08, Q10, Q13, Q14, Q15, Q18, Q21, Q22, Q24, Q25, Q27, Q28, Q29, Q30, Q31, Q33, Q34, Q35, Q37, Q38, Q39, Q40, Q41, Q42, Q43, Q44, Q45
