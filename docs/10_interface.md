# Étape 10 : l'interface et la mise en ligne

> ⚖️ Cet outil ne remplace pas un conseil juridique.

## 1. L'interface (Gradio)

Code : [src/interface.py](../src/interface.py).

```powershell
.venv\Scripts\python.exe src\interface.py
```

Puis ouvrir http://127.0.0.1:7860. L'utilisatrice écrit sa question, choisit le type
de recherche (hybride par défaut) et reçoit :

- la réponse, avec les articles cités et leurs liens Légifrance ;
- ou un refus clair, avec les articles les plus proches à vérifier ;
- les avertissements (article non étendu, date de fin prévue) ;
- toujours « Cet outil ne remplace pas un conseil juridique » et la source des données (DILA, KALI, Licence Ouverte, date).

**Vie privée :** pas d'historique des questions (`run_history=False`), pas de bouton
« flag » qui enregistre les questions, statistiques Gradio coupées. Les messages
d'erreur ne contiennent jamais la question. Les tests le vérifient
([tests/test_interface.py](../tests/test_interface.py)).

## 2. L'application dans Docker

Fichiers : [Dockerfile](../Dockerfile), [.dockerignore](../.dockerignore),
service `appli` dans [docker-compose.yml](../docker-compose.yml).

```powershell
docker compose --profile appli up -d --build
```

Puis ouvrir http://127.0.0.1:7860. L'interface tourne dans une boîte Docker et utilise
la base PostgreSQL (boîte `base`) et Ollama, qui tourne sur l'ordinateur.

Vérifié le 24/12/2026 : image de 778 Mo, la page répond, la boîte joint la base et Ollama,
et **aucun fichier `.env` n'est dans l'image** : les clés n'arrivent qu'au démarrage.

## 3. La mise en ligne gratuite : le problème

L'application a besoin de 3 choses : la **base** (articles et vecteurs), le **modèle
bge-m3** pour transformer la question en vecteur, et un **modèle de réponse** (Groq).

Ce que disent les pages officielles de Hugging Face (lues le 24/12/2026) :

- « Gradio and Docker Spaces run on compute and require a paid plan to create » :
  un compte gratuit ne peut plus créer d'application Gradio ou Docker sur processeur.
- « Free personal accounts in good standing can still host up to 2 Gradio Spaces
  running on ZeroGPU » : seule exception gratuite.
- Les connexions sortantes ne sont permises que sur les ports 80, 443 et 8080 :
  une base PostgreSQL extérieure (port 5432) serait bloquée.

Pages : [Spaces overview](https://huggingface.co/docs/hub/en/spaces-overview),
[Pricing](https://huggingface.co/pricing),
[Docker Spaces](https://huggingface.co/docs/hub/en/spaces-sdks-docker).

La décision (quelle solution de mise en ligne) revient à l'utilisateur : voir la
section 4, complétée quand le choix sera fait.

## 4. Les options étudiées

| Option | Gratuit ? | Ce qu'il faut changer | Limites |
|---|---|---|---|
| **A. Hugging Face, Gradio sur ZeroGPU** | Oui (2 applications max.) | Pas de PostgreSQL en ligne : les morceaux cherchés et leurs vecteurs partent dans des fichiers chargé en mémoire ; bge-m3 tourne dans l'application. | La recherche en ligne n'est plus exactement celle évaluée (PostgreSQL) : il faudra la re-tester. Quota de calcul gratuit limité. |
| **B. Hugging Face PRO** | Non (payant) | Rien : l'image Docker actuelle suffit (avec une base dans la boîte). | Payant : seulement avec ton accord. |
| **C. Ton PC + un tunnel** | Oui | Rien : `docker compose --profile appli up` puis un lien public temporaire (Gradio `share` ou tunnel Cloudflare). | La démo ne marche que quand ton PC est allumé ; lien temporaire. |

**Choix de l'utilisateur (24/12/2026) : option A**, Hugging Face gratuit sur ZeroGPU.

## 5. La version en ligne (option A)

Conditions lues sur la [page ZeroGPU](https://huggingface.co/docs/hub/spaces-zerogpu) le 24/12/2026 :

- compte gratuit « in good standing » : **e-mail vérifié et compte de plus de 30 jours**, 2 applications ZeroGPU au plus ;
- Gradio 4 ou plus, Python 3.12 ou 3.10, PyTorch 2.8.0 à 2.13.0 ;
- la carte graphique n'est prêtée que pendant les fonctions marquées `@spaces.GPU` ;
- temps de carte graphique par jour et par visiteur : **2 minutes** sans compte, 5 minutes avec un compte gratuit ;
- la page ne dit pas au bout de combien de temps une application inutilisée « s'endort ».

### Ce qui change dans l'application

| Version PC (évaluée à l'étape 9) | Version en ligne |
|---|---|
| Base PostgreSQL + pgvector | Fichiers chargés en mémoire ([src/exporter_donnees.py](../src/exporter_donnees.py) → `deploiement/donnees/`, 1 207 morceaux, 8,8 Mo) |
| Recherche par mots-clés : PostgreSQL, classement `ts_rank_cd` | Mêmes mots-clés (vérifiés identiques sur les 60 questions), classement **BM25** ([src/recherche_memoire.py](../src/recherche_memoire.py)) |
| Recherche par le sens : index approché HNSW | Calcul exact sur tous les morceaux |
| Vecteur de la question : bge-m3 par Ollama | bge-m3 dans l'application, sur la carte graphique prêtée ([src/vecteurs_sur_place.py](../src/vecteurs_sur_place.py)) |
| Modèle de réponse : Ollama ou Groq | Groq seulement |

Le choix de la version (PC ou en ligne) se fait par deux réglages :
`CONVENTION_DONNEES` (dossier des fichiers) et `VECTEURS_SUR_PLACE=1`. Sans eux, rien ne
change pour la version PC.

**Mots-clés identiques à PostgreSQL :** la question est découpée et réduite à ses racines
en Python (bibliothèque `snowballstemmer`), comme le fait PostgreSQL. Sur les
7 830 mots différents des textes, 12 donnaient un résultat différent : « œ » (corrigé) et
5 mots comme « époux » ou « française » (leur racine PostgreSQL est gardée dans
`info.json`). Un test compare les deux sur les 60 questions
([tests/test_recherche_memoire.py](../tests/test_recherche_memoire.py)).

### La recherche en ligne, re-testée sur les 45 questions

| Bon article… | Mots-clés PC | Mots-clés en ligne | Sens (PC = en ligne) | Hybride PC | **Hybride en ligne** |
|---|---|---|---|---|---|
| en 1re place | 15/45 | 30/45 | 26/45 | 27/45 | **36/45 (80 %)** |
| dans les 3 premiers | 27/45 | 41/45 | 39/45 | 32/45 | **43/45 (96 %)** |
| dans les 5 premiers | 29/45 | 41/45 | 42/45 | 36/45 | **43/45 (96 %)** |
| Score MRR | 0,46 | 0,78 | 0,73 | 0,69 | **0,87** |

Détail : [evaluation/resultats/rapport.md](../evaluation/resultats/rapport.md).

**Ce que ça montre :**

- La recherche par le sens donne **exactement** les mêmes chiffres qu'avec PostgreSQL :
  l'export des vecteurs est fidèle.
- Le classement **BM25** est bien meilleur que `ts_rank_cd` : BM25 donne plus de poids aux
  mots rares (« démission », « fausse couche ») qu'aux mots fréquents (« salarié »).
  `ts_rank_cd` ne le fait pas. Du coup, l'hybride redevient la meilleure recherche.
- **Prudence :** BM25 a été choisi parce que PostgreSQL n'est pas disponible en ligne, avec
  ses réglages habituels (k1 = 1,2, b = 0,75), sans rien ajuster sur ces questions. Mais ces
  chiffres viennent des mêmes 45 questions que l'étape 9 : il faudrait de nouvelles
  questions pour les confirmer.
- **À faire plus tard :** utiliser aussi BM25 dans la version PC.

### Vérifié sur le PC (24/12/2026)

- **Vecteurs :** bge-m3 dans l'application (sentence-transformers) et bge-m3 par Ollama
  donnent les mêmes vecteurs : similarité ≥ 0,99999 sur les 60 questions. On peut donc
  garder les vecteurs des morceaux calculés par Ollama.
- **Le dossier à envoyer :** [deploiement/preparer_space.py](../deploiement/preparer_space.py)
  crée `deploiement/space/` (8,8 Mo, aucun fichier `.env`, aucun fichier de plus de 10 Mo).
- **L'application de ce dossier, lancée comme sur Hugging Face** (mêmes bibliothèques,
  Gradio 6.34.0, sans base ni Ollama pour les vecteurs) : la page s'ouvre, la recherche
  trouve l'article 5.7 en 1re place pour une question sur le congé de mariage, la date des
  données s'affiche. Pour ce test, la réponse a été écrite par Ollama (quota Groq épuisé ce
  jour-là), qui a refusé : c'est la faiblesse déjà vue à l'étape 9.

**Pas encore vérifié (seulement possible sur Hugging Face) :** l'installation avec torch
2.13 et Python 3.12, le prêt de la carte graphique pendant la recherche, le temps de
réponse en ligne.

### Ce que l'utilisateur fait lui-même

1. Un compte Hugging Face avec e-mail vérifié, **créé il y a plus de 30 jours**.
2. Créer le Space : SDK **Gradio**, matériel **ZeroGPU**, public.
3. Envoyer le contenu de `deploiement/space/` (onglet *Files*).
4. Dans *Settings* → *Variables and secrets*, ajouter le secret `GROQ_CLE_API`
   (et, si souhaité, `LANGFUSE_PUBLIC_KEY` et `LANGFUSE_SECRET_KEY`). La clé n'est jamais
   écrite dans un fichier.

## Petit lexique

| Mot | Sens simple |
|---|---|
| **Gradio** | Une bibliothèque Python qui fabrique une page web à partir de quelques lignes de code. |
| **Image Docker** | Le « modèle » d'une boîte : tout ce qu'il faut pour lancer l'application, prêt à copier. |
| **Hébergeur** | Une entreprise qui fait tourner l'application sur ses ordinateurs, accessible par un lien. |
| **Port** | Un numéro de « porte » d'un ordinateur (7860 pour l'interface, 5432 pour PostgreSQL). |
| **Tunnel** | Un passage qui rend une application de ton PC visible sur Internet par un lien. |
| **Space** | Une application hébergée sur Hugging Face, avec son propre lien. |
| **ZeroGPU** | L'offre de Hugging Face qui prête une carte graphique quelques secondes, seulement quand l'application en a besoin. |
| **Carte graphique (GPU)** | Une puce très rapide pour les calculs des modèles d'IA. |
| **BM25** | Une formule classique pour classer les textes par mots-clés : un mot rare compte plus qu'un mot fréquent. |
