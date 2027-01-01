# Étape 9 : l'évaluation

> ⚖️ Cet outil ne remplace pas un conseil juridique.

## 1. Les 60 questions

Fichier : [evaluation/questions.json](../evaluation/questions.json).
Page de vérification : [evaluation/verification.md](../evaluation/verification.md).

- **45 questions avec une réponse** dans la convention Syntec : préavis, période d'essai,
  indemnités, congés, maladie, maternité, heures supplémentaires, dimanche, nuit,
  déplacements, télétravail, forfait jours, activité partielle, prévoyance…
- **15 questions sans réponse** : 11 dont la règle est ailleurs (Code du travail, Urssaf,
  entreprise : renouvellement d'un CDD, voiture de fonction, grève…), 2 sur les salaires
  minimaux (hors champ en V1), 2 sans rapport avec le travail.

Pour chaque question avec réponse, le fichier donne :

- l'**article attendu** (et parfois d'autres articles acceptés) ;
- un **extrait** de l'article, recopié mot pour mot : le script
  [src/preparer_evaluation.py](../src/preparer_evaluation.py) vérifie qu'il est bien dans
  l'article, sinon il s'arrête ;
- les **éléments attendus** dans la réponse (ex. « 3 mois » ou « trois mois »).

Un même texte peut se trouver dans plusieurs articles (par exemple un avenant qui recopie
la règle). Le script cherche ces articles et les **accepte aussi** (22 en tout).

**Vérification :** les questions ont été écrites à partir des articles de la base, puis
relues par l'utilisateur avec les liens Légifrance. Le 24/12/2026, il a déclaré dans la
conversation les avoir relues sans trouver d'erreur ; les 60 cases ont été cochées sur
cette déclaration.

## 2. Ce qu'on mesure

Script : [src/evaluer.py](../src/evaluer.py).

| Mesure | Comment |
|---|---|
| **Bon article trouvé** | Le bon article est-il dans les 5 premiers résultats de la recherche ? |
| **Bon article cité** | La réponse cite-t-elle [n] un article accepté ? |
| **Élément attendu présent** | La réponse contient-elle « 3 mois » (ou une variante prévue) ? |
| **Réponse juste** | Bon article cité **et** élément attendu présent. |
| **Bon refus** | Pour les 15 questions sans réponse : l'outil refuse-t-il ? |
| **Temps, jetons, coût** | Mesurés à chaque question. |

**Limite de la mesure :** « réponse juste » est vérifié par des règles simples, pas par une
lecture humaine. Une réponse peut contenir le bon chiffre et une phrase fausse à côté. Les
réponses notées fausses sont relues une par une (section 5).

## 3. Les 3 recherches (sans modèle d'IA)

Les 45 questions avec réponse, posées **telles quelles** (sans la reformulation de l'assistant).

| | Mots-clés | Sens | Hybride |
|---|---|---|---|
| Bon article en 1re place | 15/45 (33 %) | 26/45 (58 %) | 27/45 (60 %) |
| Bon article dans les 3 premiers | 27/45 (60 %) | 39/45 (87 %) | 32/45 (71 %) |
| Bon article dans les 5 premiers | 29/45 (64 %) | **42/45 (93 %)** | 36/45 (80 %) |
| Score MRR (1 = toujours 1er) | 0,46 | **0,73** | 0,69 |
| Temps médian | 0,03 s | 2,21 s | 2,25 s |

**Ce que ça montre :**

- La recherche **par mots-clés** est très rapide mais rate souvent : les questions de la
  vie courante n'utilisent pas les mots du texte (« fausse couche » au lieu de
  « interruption spontanée de grossesse »).
- La recherche **par le sens** est la meilleure sur ces 45 questions.
- La recherche **hybride** place un peu plus souvent le bon article en 1re place (27 contre 26),
  mais le perd plus souvent des 5 premiers. Raison : quand la recherche par mots-clés ne
  trouve pas l'article (13 questions), la fusion fait passer devant lui des articles trouvés
  par les deux recherches, même moins pertinents. Quand les deux le trouvent, l'hybride est
  devant (9 questions).
- À l'étape 7, sur 9 questions jugées d'après les titres, l'hybride semblait le meilleur. Avec
  45 questions vérifiées, ce n'est plus vrai : **un petit essai peut tromper**.

Le temps de la recherche par le sens vient surtout du calcul du vecteur de la question par
bge-m3 sur le processeur du PC.

## 4. L'assistant complet

Chaque question passe par tout l'assistant : masquage, analyse (reformulation et tri),
recherche hybride, vérification des extraits, réponse ou refus. Tableaux complets, produits
par le script : [evaluation/resultats/rapport.md](../evaluation/resultats/rapport.md).

### 4.1 Un défaut trouvé grâce à l'évaluation (version 1 → version 2)

Le premier essai avec Groq (version 1) refusait trop souvent : **7 refus à tort sur
25 questions**. En relisant ces refus, on a vu que l'étape « vérifier » ne lisait que les
1 200 premiers caractères de chaque extrait, alors que la règle était parfois plus loin
(par exemple entre le 1 354e et le 1 772e caractère pour Q05). Le modèle disait donc
honnêtement « je ne vois pas la réponse ».

Correction : l'étape « vérifier » lit maintenant l'extrait entier (3 000 caractères au plus).
L'essai version 1 a été arrêté et gardé à part pour la comparaison ; tous les essais
ci-dessous sont en **version 2**.

### 4.2 Résultats version 2

**Groq n'a pas pu faire les 60 questions.** Son offre gratuite donne, sur ce compte,
100 appels au modèle par jour, rendus un par un toutes les 14 minutes environ (864 s).
Une question à l'assistant demande en moyenne 3 appels. Après le premier essai (version 1)
et les essais de mise au point, l'essai version 2 s'est arrêté à **9 questions sur 60**
(Q01 à Q09). Le script garde les résultats et reprendra plus tard au même endroit ; les
chiffres seront complétés dans un prochain commit.

Pour comparer honnêtement, le tableau met les deux modèles **sur les mêmes 9 questions**,
puis Ollama sur les 60.

| Mesure | Groq, 9 questions | Ollama, mêmes 9 questions | Ollama, 60 questions |
|---|---|---|---|
| Bon article parmi les 5 lus | 8/9 | 6/9 | 28/45 (62 %) |
| **Réponse juste** | **8/9** | 6/9 | 16/45 (36 %) |
| Refus alors que la réponse existe | 1/9 | 3/9 | 20/45 (44 %) |
| **Bons refus** (15 questions sans réponse) | pas encore testé | – | **15/15 (100 %)** |
| Refus avec le bon motif | pas encore testé | – | 12/15 |
| Temps médian par question | 8,7 s | 215 s | 209 s |
| Jetons par question (moyenne) | 5 623 | – | 3 946 |
| Coût | 0 € | 0 € | 0 € |

9 questions, c'est **trop peu pour conclure** : un écart de 2 questions peut venir du hasard.
Ce qu'on peut dire : sur ces 9 questions, Groq fait au moins aussi bien qu'Ollama, et
environ 24 fois plus vite.

### 4.3 Groq sur les 60 questions, avec la recherche de la démo en ligne

Règle écrite le 1er janvier 2027, avant la première réponse :

- **Les 60 questions sont posées une seule fois**, y compris les 9 déjà faites avec l'autre
  recherche. Le résultat porte ainsi sur une seule version : celle de la démo en ligne.
- **Rien ne change pendant l'essai :** mêmes consignes, même modèle (`openai/gpt-oss-120b`),
  mêmes règles de jugement, même base du 23 décembre 2026.
- **Une question est recommencée seulement** si le quota est vide ou si le service est en
  panne, jamais parce que la réponse est mauvaise. Les pannes sont comptées.
- **Tous les résultats sont publiés**, bons ou mauvais. L'essai des 9 questions reste ci-dessus.

Le quota gratuit étale l'essai sur environ deux jours :

```powershell
ollama serve                                   # seulement pour transformer la question en vecteur
$env:CONVENTION_DONNEES = "deploiement\donnees"
.venv\Scripts\python.exe src\evaluer.py assistant --fournisseur groq --attendre
```

### 4.3 Ce que ça montre

- **Les refus sont fiables avec Ollama** : aucune réponse inventée sur les 15 questions
  sans réponse (Groq n'est pas encore arrivé à ces questions). C'est le point le plus important pour un outil juridique.
- **Le petit modèle local (qwen2.5:7b) refuse beaucoup trop** : 20 refus à tort sur 45.
  Il se trompe dès l'analyse : 7 questions sont classées « salaires » à tort (indemnité de
  licenciement, congés payés, prime de vacances, prévoyance…) et sont refusées sans même
  chercher. Il refuse aussi 5 fois alors que le bon article est en 1re ou 2e place.
- **Le petit modèle numérote mal ses sources** : il écrit « [2] » alors qu'on ne lui a
  donné qu'un article, ou « [4.4] » (le numéro de l'article) au lieu de « [1] ». La réponse
  est juste, mais la mesure automatique la compte fausse. L'outil affiche alors tous les
  articles lus avec l'avertissement « La réponse ne cite pas d'article précis » : la
  personne peut quand même vérifier.
- **Le temps** : environ 3 min 30 par question sur le PC (sans carte graphique), contre une
  dizaine de secondes avec Groq.
- **Le coût** : 0 € dans les deux cas. Groq gratuit est limité (100 questions au modèle
  par jour sur ce compte, soit une trentaine de questions à l'assistant).

**Décision :** Groq par défaut pour la démo. Ollama reste possible pour garder les questions
sur le PC, en sachant qu'il refuse plus souvent.

On n'a **pas** retouché les consignes en regardant ces 60 questions : sinon on
« apprendrait » le test et les chiffres ne voudraient plus rien dire.

## 5. Relecture des réponses notées fausses (Ollama)

Les 29 réponses notées fausses ont été classées par cause :

| Cause | Nombre | Questions |
|---|---|---|
| Refus avant recherche : classée « salaires » à tort | 7 | Q07, Q13, Q24, Q28, Q30, Q44, Q45 |
| Refus : le bon article n'était pas parmi les 5 lus | 8 | Q06, Q08, Q18, Q29, Q33, Q39, Q42, Q43 |
| Refus alors que le bon article était lu | 5 | Q10, Q15, Q22, Q25, Q34 |
| Réponse donnée, bon article lu mais mal cité | 6 | Q14, Q21, Q31, Q38, Q40, Q41 |
| Réponse donnée, bon article pas lu | 2 | Q27, Q37 |
| Bon article cité, élément attendu absent | 1 | Q35 |

À la relecture, **5 réponses sont justes sur le fond** : Q14, Q21, Q31, Q41 (bonne règle,
mauvais numéro de source) et Q40 (« 218 jours », pris dans l'article 4.6 qui dit la même
chose que l'article attendu 4.3). Avec elles, Ollama donnerait 21 bonnes réponses sur 45
au lieu de 16. Le chiffre officiel reste 16 : la règle de mesure ne change pas après coup.

Sur les questions sans réponse, Ollama refuse toujours, mais 3 fois avec un motif
différent de celui attendu (Q47 et Q60 classées « salaires », Q54 « sans rapport ») :
le message affiché est moins précis, mais rien n'est inventé.

Groq : la seule réponse notée fausse (Q08, « Pendant son préavis de licenciement, un salarié peut-il
s'absenter pour chercher un emploi ? ») est un refus. Le bon article n'était pas parmi les 5 lus : c'est la
recherche qui l'a raté (Q08 fait partie des 9 questions ratées par la recherche hybride,
section 3), pas le modèle.

**Conséquence pour la démo :** avec le Groq gratuit, la démo ne pourra répondre qu'à une
trentaine de questions par jour, tous visiteurs confondus. Il faudra l'écrire sur la page.

## Petit lexique

| Mot | Sens simple |
|---|---|
| **Évaluation** | Mesurer la qualité de l'outil sur des questions dont on connaît la bonne réponse. |
| **Jeu de test** | L'ensemble des questions d'évaluation (ici 60). |
| **MRR** | Une note de 0 à 1 : 1 si le bon article est toujours 1er, 0,5 s'il est en moyenne 2e… |
| **Refus à tort** | L'outil dit « je n'ai pas trouvé » alors que la réponse est dans la convention. |
| **Médiane** | La valeur du milieu : la moitié des questions vont plus vite, l'autre moitié plus lentement. |
