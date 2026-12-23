# Étape 3 : le cahier des charges

Ce document dit **ce que fait la version 1** (V1) et **ce qu'elle ne fait pas**.
Chaque besoin a une priorité :

- **Indispensable** : sans lui, la V1 n'est pas terminée.
- **Souhaitable** : on le fait si le temps le permet.
- **Plus tard** : hors de la V1, noté pour une prochaine version.

## 1. Ce que fait la V1

### A. Les données

| N° | Besoin | Priorité |
|---|---|---|
| D1 | Seulement la convention **Syntec (IDCC 1486)**, depuis la base KALI de la DILA. | Indispensable |
| D2 | Seulement les **articles en vigueur** : l'article ET son texte sont en vigueur, et la date de fin n'est pas passée (règle de l'étape 2). | Indispensable |
| D3 | Chaque article garde : son identifiant, son numéro, son titre, le titre du texte et de la section, son état (étendu ou non), sa date de début, son lien Légifrance. | Indispensable |
| D4 | Les articles vides sont écartés, les tableaux sont transformés en texte lisible, les articles très longs sont découpés en morceaux. | Indispensable |
| D5 | Les données sont rangées dans **PostgreSQL** (une base de données), avec **pgvector** pour la recherche par le sens. | Indispensable |
| D6 | Appliquer les fichiers de mise à jour quotidiens publiés après le stock du 08/11/2026. | Souhaitable |
| D7 | La date des données est toujours affichée (« Textes à jour au … »). | Indispensable |

### B. La recherche

| N° | Besoin | Priorité |
|---|---|---|
| R1 | Recherche **par mots-clés** : trouve les articles qui contiennent les mots de la question. | Indispensable |
| R2 | Recherche **par le sens** : trouve les articles qui parlent du même sujet, même avec d'autres mots (« démission » ↔ « rupture à l'initiative du salarié »). | Indispensable |
| R3 | Recherche **hybride** : les deux ensemble. | Indispensable |
| R4 | On peut choisir le type de recherche, pour les comparer à l'étape 9. | Indispensable |

### C. L'assistant

| N° | Besoin | Priorité |
|---|---|---|
| A1 | L'utilisatrice pose une question en français courant. | Indispensable |
| A2 | L'assistant **cherche**, puis **vérifie** que les articles trouvés répondent vraiment à la question, puis **répond**. | Indispensable |
| A3 | La réponse est courte et s'appuie **seulement** sur les articles trouvés. | Indispensable |
| A4 | Chaque réponse cite **l'article exact** (numéro ou titre, texte d'origine) avec son **lien Légifrance**. | Indispensable |
| A5 | Si l'article n'est **pas étendu**, la réponse le signale : il ne s'applique pas à toutes les entreprises. | Indispensable |
| A6 | Si les textes ne suffisent pas, l'assistant **refuse** et le dit clairement (« Je n'ai pas trouvé la réponse dans la convention Syntec »). | Indispensable |
| A7 | La phrase **« Cet outil ne remplace pas un conseil juridique »** est toujours affichée. | Indispensable |
| A8 | Les sources sont citées : DILA, adresse de téléchargement, nom et date du fichier (obligation de la licence). | Indispensable |

### D. La vie privée

| N° | Besoin | Priorité |
|---|---|---|
| P1 | **Aucune donnée personnelle n'est enregistrée.** Les questions ne sont pas stockées en base. | Indispensable |
| P2 | Le suivi des réponses (**Langfuse**) n'enregistre qu'une question **masquée** : noms, e-mails, téléphones et numéros de sécurité sociale sont remplacés par `[MASQUÉ]` avant l'envoi. | Indispensable |
| P3 | Un message prévient l'utilisatrice : « N'écrivez pas de nom ni d'information personnelle. » | Indispensable |

> ⚠️ Le masquage automatique des noms n'est jamais parfait. C'est pourquoi P3
> existe, et le masquage sera testé à l'étape 9.

### E. L'interface et la mise en ligne

| N° | Besoin | Priorité |
|---|---|---|
| I1 | Une page web simple (**Gradio**) : une zone de question, la réponse, la liste des articles cités. | Indispensable |
| I2 | Une **API** (FastAPI) : une adresse qu'un autre programme peut appeler pour poser une question. | Indispensable |
| I3 | Une démo **gratuite** accessible par un lien. | Indispensable |
| I4 | Tout se lance avec **Docker** (une « boîte » qui contient le programme et tout ce dont il a besoin). | Indispensable |
| I5 | Des tests automatiques lancés à chaque envoi sur GitHub (**GitHub Actions**). | Indispensable |

### F. L'évaluation

| N° | Besoin | Priorité |
|---|---|---|
| E1 | **60 questions de test**, dont **15 sans réponse** dans la convention. | Indispensable |
| E2 | Pour chaque question, la réponse attendue et l'article attendu sont **vérifiés par toi** sur le texte. | Indispensable |
| E3 | On mesure : bons articles trouvés, réponses fidèles au texte, bons refus, temps de réponse, coût. | Indispensable |
| E4 | On compare les 3 types de recherche (mots-clés, sens, hybride). | Indispensable |

## 2. Ce que la V1 ne fait pas

- **Pas d'autres conventions.** Les hôtels-cafés-restaurants (IDCC 1979) et le
  commerce alimentaire (IDCC 2216) viendront **plus tard**, quand Syntec
  fonctionnera bien.
- **Pas de Code du travail**, pas de jurisprudence, pas d'accord d'entreprise.
  Si une question en dépend, l'assistant le dit au lieu de répondre.
- **Pas de calcul** : ni indemnité, ni salaire, ni date de fin de préavis.
  L'assistant donne la règle, pas le résultat.
- **Pas de conseil personnalisé** sur la situation d'un salarié.
- **Pas de comptes utilisateurs** ni d'historique des questions.
- **Pas d'anciennes versions** des articles : seulement ce qui est en vigueur aujourd'hui.
- **Aucun service payant** sans ton accord.

## 3. Les objectifs à atteindre

Ce sont des **objectifs choisis**, pas des résultats. Ils pourront être ajustés
après les premières mesures de l'étape 9, en expliquant pourquoi.

| Mesure | Objectif V1 |
|---|---|
| Le bon article est dans les 5 premiers résultats de recherche | au moins 8 questions sur 10 |
| Réponses fidèles au texte (rien d'inventé) | au moins 9 réponses sur 10 |
| Bons refus sur les 15 questions sans réponse | au moins 12 sur 15 |
| Article non en vigueur cité | aucun |
| Temps de réponse | moins de 15 secondes en moyenne |
| Coût | 0 € (solution gratuite) |

## 4. Les contraintes

- Les outils imposés : Python, PostgreSQL + pgvector, LangGraph, FastAPI, Gradio,
  Docker, Langfuse, GitHub Actions.
- Le modèle d'IA est choisi **par toi** à l'étape 4, entre une solution gratuite en
  ligne et une solution locale avec Ollama.
- Aucune clé ni aucun mot de passe dans le code : tout est dans le fichier `.env`.

## 5. Ce qu'il reste à vérifier

- **Le format du lien Légifrance** (`https://www.legifrance.gouv.fr/conv_coll/id/<identifiant>`) :
  à vérifier à la main dans un navigateur, car Légifrance bloque les programmes.
- **La démo en ligne avec Ollama** : un modèle local ne tourne pas sur un hébergement
  gratuit classique. Ce point pèsera dans le choix du modèle à l'étape 4.

## Petit lexique

| Mot | Sens simple |
|---|---|
| **Cahier des charges** | Le document qui fixe ce que l'outil doit faire, avant de le construire. |
| **V1** | Version 1 : la première version complète et utilisable. |
| **PostgreSQL** | Un logiciel de base de données, gratuit et très utilisé. |
| **pgvector** | Une extension de PostgreSQL pour ranger et comparer des « vecteurs » (le sens d'un texte transformé en nombres). |
| **Recherche hybride** | Mélange de la recherche par mots-clés et de la recherche par le sens. |
| **API** | Une adresse qu'un programme appelle pour utiliser un service, sans passer par la page web. |
| **Docker** | Un outil qui met le programme dans une « boîte » qui marche pareil sur tous les ordinateurs. |
| **Langfuse** | Un outil qui enregistre ce que fait l'assistant (étapes, temps, coût) pour le surveiller. |
| **Masquer** | Remplacer une information personnelle par `[MASQUÉ]` avant de l'enregistrer. |
