# Convention Claire

**Quelle règle de ma convention collective s'applique, et dans quel article la vérifier ?**

Convention Claire aide la personne chargée des RH d'une petite entreprise à trouver la
règle de sa convention collective, **avec l'article exact et son lien Légifrance**. Si les
textes ne contiennent pas la réponse, l'outil le dit au lieu d'inventer.

Première convention traitée : **Syntec (IDCC 1486)** : bureaux d'études, ingénierie,
conseil, numérique.

![Tests](https://github.com/Imranch4/Convention-Claire/actions/workflows/tests.yml/badge.svg)

> ⚖️ **Cet outil ne remplace pas un conseil juridique.** Vérifiez toujours l'article cité
> avant de l'appliquer.

**Démo en ligne :** pas encore publiée. La version en ligne est prête et testée sur le PC
(voir [docs/10_interface.md](docs/10_interface.md)) ; Hugging Face demande un compte de
plus de 30 jours pour l'hébergement gratuit.

![Une question, la réponse et l'article cité avec son lien Légifrance](docs/images/reponse.png)

## Résultats

Évaluation sur **60 questions** dont les réponses attendues ont été relues avec les liens
Légifrance : 45 questions ont une réponse dans la convention, 15 n'en ont pas (règle du Code
du travail, salaires minimaux, sans rapport). Détail : [docs/09_evaluation.md](docs/09_evaluation.md).

**La recherche** (le bon article est-il trouvé ?), sur les 45 questions avec réponse :

| Bon article… | Mots-clés | Sens | Hybride |
|---|---|---|---|
| en 1re place, version PC (PostgreSQL) | 15/45 | 26/45 | 27/45 |
| dans les 5 premiers, version PC | 29/45 | **42/45** | 36/45 |
| en 1re place, version en ligne (BM25) | 30/45 | 26/45 | **36/45** |
| dans les 5 premiers, version en ligne | 41/45 | 42/45 | **43/45** |

**L'assistant complet** (version 2) :

| | Groq, gpt-oss-120b (en ligne) | Ollama, qwen2.5:7b (sur le PC) |
|---|---|---|
| Réponses justes (bon article cité + bonne règle) | 8/9 questions testées | 16/45 |
| Refus alors que la réponse existe | 1/9 | 20/45 |
| Bons refus sur les 15 questions sans réponse | pas encore testé | **15/15** |
| Temps médian par question | 8,7 s | 209 s |
| Coût | 0 € (offre gratuite) | 0 € (sur le PC) |

- **Aucune réponse inventée** sur les 15 questions sans réponse avec Ollama.
- L'évaluation a trouvé un **vrai défaut** : la vérification ne lisait que le début des
  articles et refusait à tort (7 refus sur 25 avec Groq). Corrigé en version 2.
- Le **petit modèle local refuse beaucoup trop** : 7 questions sont classées « salaires »
  à tort, et il numérote mal ses sources. Le grand modèle (Groq) est meilleur et 25 fois
  plus rapide, mais l'offre gratuite limite le nombre de questions par jour (les essais
  Groq sur les 60 questions ne sont donc pas finis : 9 faites).
- Un **petit essai peut tromper** : sur 9 questions (étape 7), l'hybride semblait la
  meilleure recherche ; sur 45 questions vérifiées, non. Puis le classement BM25 de la
  version en ligne l'a rendue meilleure : un changement de formule compte plus que
  l'impression d'un essai.

## Comment ça marche

```mermaid
flowchart LR
    KALI["Base KALI (DILA)<br/>stock + mises à jour"] --> EXT["Python<br/>garder les articles<br/>en vigueur"]
    EXT --> PG[("PostgreSQL + pgvector<br/>articles, morceaux,<br/>vecteurs bge-m3")]
    Q["Question"] --> M["Masquer<br/>noms, e-mails…"]
    M --> A["Analyser<br/>(hors champ ?)"]
    A --> R["Chercher<br/>mots-clés + sens"]
    PG --> R
    R --> V["Vérifier<br/>les extraits<br/>répondent-ils ?"]
    V -->|oui| REP["Répondre<br/>en citant [1]"]
    V -->|non| REF["Refuser<br/>+ articles proches"]
    REP --> UI["Gradio"]
    REF --> UI
```

L'assistant est un graphe **LangGraph**. Le modèle de réponse est **Groq** (en ligne,
gratuit) ou **Ollama** (sur le PC), au choix par un réglage. Chaque étape est suivie dans
**Langfuse**, avec la question déjà masquée.

Les règles principales :

1. **Seulement les articles en vigueur aujourd'hui** : ce sont les dates qui décident.
   Exemple : 106 articles sur la complémentaire santé sont marqués « abrogés », mais
   seulement à partir du 01/01/2027 ; ils s'appliquent donc encore.
2. **Toujours citer** : chaque réponse renvoie à un article numéroté avec son lien
   Légifrance. L'outil signale aussi un article non étendu ou qui cessera bientôt de
   s'appliquer.
3. **Refuser plutôt qu'inventer** : si les extraits trouvés ne contiennent pas la règle,
   l'outil le dit et montre les articles les plus proches.
4. **Salaires minimaux hors champ** dans cette version : 20 grilles de 2001 à 2025 restent
   marquées « en vigueur » dans la base officielle, et un montant périmé serait dangereux.
5. **Recherche hybride** : par mots-clés (mots réduits à leur racine, sans accents) et par
   le sens (vecteurs bge-m3), puis fusion des deux classements (RRF).

Quand les textes ne répondent pas (ici une question de salaire, hors champ), l'outil le
dit et donne le lien à consulter :

![Un refus clair : les salaires minimaux ne sont pas traités, avec le lien Légifrance à consulter](docs/images/refus.png)

Méthode complète : [cahier des charges](docs/03_cahier_des_charges.md),
[architecture](docs/04_architecture.md), [données](docs/06_donnees.md),
[recherche](docs/07_recherche.md), [assistant](docs/08_assistant.md).

## Qualité

- **90 tests Python (pytest)** sur le PC : nettoyage des textes, règle « en vigueur »,
  recherche, masquage des données personnelles, assistant, API, interface, évaluation.
  Ceux qui demandent la base ou Ollama sont sautés sur GitHub Actions.
- **GitHub Actions** relance les tests à chaque `git push`.
- **Évaluation reproductible** : `src/evaluer.py` relance les 60 questions, reprend là
  où il s'est arrêté et écrit le rapport
  [evaluation/resultats/rapport.md](evaluation/resultats/rapport.md).
- Les extraits attendus sont contrôlés **mot pour mot** dans les articles par un script.

## Vie privée et licences

- Les noms, e-mails, numéros de téléphone et de sécurité sociale sont **masqués avant**
  d'envoyer la question au modèle et au suivi Langfuse ([src/masquage.py](src/masquage.py)).
- L'interface **n'enregistre pas les questions** : pas d'historique, pas de bouton
  « signaler », statistiques Gradio coupées, messages d'erreur sans la question.
- Les clés (Groq, Langfuse) restent dans le fichier `.env`, qui ne va jamais sur GitHub ni
  dans l'image Docker.
- Textes : **DILA, base KALI**, sous **Licence Ouverte**. Liens vers Légifrance.
- Code : [licence MIT](LICENSE). Elle ne couvre pas les textes de la DILA, qui gardent la
  leur.

## Limites

- **Pas un avis juridique** : l'outil aide à trouver l'article ; il ne remplace ni la
  lecture du texte, ni un juriste. Un accord d'entreprise ou le contrat peuvent prévoir
  mieux.
- **Évaluation encore petite** : 60 questions écrites pour ce projet, à partir des
  articles. Les chiffres de la version en ligne viennent des mêmes 45 questions : il
  faudrait de nouvelles questions pour les confirmer. Groq n'a fait que 9 questions.
- **« Réponse juste » est mesurée par des règles simples** (bon article cité, bon chiffre
  présent), pas par une lecture humaine de chaque réponse.
- **Une seule convention** (Syntec). Les conventions HCR et commerce alimentaire viendront
  quand Syntec fonctionnera bien.
- **Salaires minimaux non traités.**
- **Le masquage des noms n'est pas parfait** : un prénom seul en début de phrase
  (« Paul est absent ») peut passer. L'interface demande de ne pas écrire de nom.
- **Les données vieillissent** : base du 23/12/2026, à recharger après le 01/01/2027.
- **Groq gratuit** : environ 30 questions par jour en tout ; au-delà, l'outil demande de
  réessayer plus tard :

  ![Message affiché quand la limite gratuite du modèle est atteinte](docs/images/limite.png)

## Refaire le projet

Prérequis : Python 3.13, Git, Docker Desktop et Ollama. Les vecteurs prennent environ
34 minutes sur un processeur sans carte graphique.

```powershell
git clone https://github.com/Imranch4/Convention-Claire.git
cd Convention-Claire
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env      # puis remplir le mot de passe et, si besoin, les clés
ollama pull bge-m3
ollama pull qwen2.5:7b

# 1. Télécharger dans data\raw\ le stock KALI et, dans data\raw\maj\, les mises à jour :
#    https://echanges.dila.gouv.fr/OPENDATA/KALI/
# 2. Construire la base
docker compose up -d
.venv\Scripts\python.exe src\extraire_convention.py --idcc 1486
.venv\Scripts\python.exe src\charger_base.py --idcc 1486

# 3. Tester et lancer l'interface (http://127.0.0.1:7860)
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe src\interface.py

# 4. Évaluer
.venv\Scripts\python.exe src\evaluer.py recherche
.venv\Scripts\python.exe src\evaluer.py assistant --fournisseur ollama
.venv\Scripts\python.exe src\evaluer.py rapport
```

Version en ligne (sans base) : `src\exporter_donnees.py` puis
`deploiement\preparer_space.py` ([docs/10_interface.md](docs/10_interface.md)).

## Les étapes du projet

| Étape | Document |
|---|---|
| 1. Besoin | [docs/01_besoin.md](docs/01_besoin.md) |
| 2. Faisabilité | [docs/02_faisabilite.md](docs/02_faisabilite.md) |
| 3. Cahier des charges | [docs/03_cahier_des_charges.md](docs/03_cahier_des_charges.md) |
| 4. Architecture | [docs/04_architecture.md](docs/04_architecture.md) |
| 5. Organisation | [docs/05_organisation.md](docs/05_organisation.md) |
| 6. Données | [docs/06_donnees.md](docs/06_donnees.md) |
| 7. Recherche | [docs/07_recherche.md](docs/07_recherche.md) |
| 8. Assistant | [docs/08_assistant.md](docs/08_assistant.md) |
| 9. Évaluation | [docs/09_evaluation.md](docs/09_evaluation.md) |
| 10. Interface et mise en ligne | [docs/10_interface.md](docs/10_interface.md) |

Outils : Python, PostgreSQL + pgvector, LangGraph, FastAPI, Gradio, Docker, Langfuse,
GitHub Actions, Ollama (qwen2.5:7b, bge-m3), Groq (gpt-oss-120b).
