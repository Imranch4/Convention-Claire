# Étape 8 : l'assistant

> ⚖️ Cet outil ne remplace pas un conseil juridique.

## 1. Le parcours d'une question

Code : [src/assistant.py](../src/assistant.py), construit avec **LangGraph**.

```mermaid
flowchart LR
    Q[Question] --> M[masquer]
    M --> A[analyser]
    A -->|hors champ| R[refuser]
    A --> C[chercher]
    C --> V[vérifier]
    V -->|extraits suffisants| P[répondre]
    V -->|pas assez| R
```

| Étape | Qui la fait | Ce qu'elle fait |
|---|---|---|
| **masquer** | le code | Retire les données personnelles. Après cette étape, rien ne voit la question d'origine. |
| **analyser** | le modèle | Réécrit la question avec les mots du droit (« depuis chez lui » → « télétravail ») et repère les questions hors champ. |
| **chercher** | le code | Recherche hybride (étape 7), 10 articles. Les articles « Modification de l'article… » passent en fin de liste, puis on garde les 5 premiers. |
| **vérifier** | le modèle | Lit les 5 extraits et dit s'ils suffisent pour répondre, et lesquels sont utiles. |
| **répondre** | le modèle + le code | Le modèle répond avec **seulement** les articles retenus (3 au plus), en les citant [1], [2]. Le **code** ajoute ensuite les liens Légifrance, les avertissements et la source des données. Le modèle ne fabrique aucun lien. |
| **refuser** | le code | Message clair, sans invention. Si la recherche a trouvé des articles proches, on les montre pour que la personne vérifie elle-même. |

Chaque réponse affiche toujours :
- « Cet outil ne remplace pas un conseil juridique. »
- « Textes : DILA, base KALI, Licence Ouverte. Données à jour au 2026-12-23. »
- un avertissement si un article cité est **non étendu**, s'il **cesse de s'appliquer** à une
  date prévue (exemple : la complémentaire santé au 01/01/2027) ou si son extension n'est pas précisée.

Utilisation dans le terminal :

```powershell
.venv\Scripts\python.exe src\assistant.py "Quelle est la durée du préavis d'un cadre ?"
```

## 2. Trois décisions prises pendant l'étape

1. **Les salaires minimaux sont hors champ en V1** (décision prise à l'étape 8). KALI garde
   20 textes de salaires « en vigueur », de 2001 à 2025, et l'outil risquerait de citer une
   vieille grille. Une question sur le **montant** d'un salaire minimum reçoit un refus avec
   le lien vers la convention sur Légifrance.
2. **La recherche ne lit que le texte de base et les textes attachés.** Une colonne
   `categorie` a été ajoutée à la base : base 80 articles, attachés 913, salaires 78,
   extensions 43. Les salaires et les arrêtés d'extension sont exclus de la recherche.
3. **Les articles « Modification de l'article… »** (des avenants) sont classés après les
   autres, car ils parlent d'un changement et non de la règle elle-même.

## 3. Les données personnelles

Code : [src/masquage.py](../src/masquage.py). Le masquage a lieu **avant** tout le reste :
le modèle, la recherche et Langfuse ne voient que la question masquée.

Ce qui est remplacé par `[MASQUÉ]` : e-mail, IBAN, numéro de sécurité sociale, téléphone,
adresse simple, numéro de 6 chiffres ou plus, « Mme / M. + nom », « le salarié / mon collègue /
s'appelle + Nom », et un mot avec une majuscule au milieu d'une phrase (sauf une liste de
mots autorisés comme Syntec, ETAM, CSE…).

Exemple réel : « Mme Martin, notre comptable, … » devient « [MASQUÉ], notre comptable, … ».

**Limite connue :** un prénom seul en début de phrase (« Julie veut savoir… ») n'est pas
reconnu. Le masquage réduit le risque, il ne le supprime pas. L'API ne garde aucune question
dans un fichier, et ses messages d'erreur ne contiennent jamais la question.

## 4. Les deux modèles

Code : [src/llm.py](../src/llm.py). Un seul réglage dans `.env` : `LLM_FOURNISSEUR=ollama`
ou `LLM_FOURNISSEUR=groq`.

| | **Ollama** (local) | **Groq** (en ligne, offre gratuite) |
|---|---|---|
| Modèle | qwen2.5:7b | openai/gpt-oss-120b |
| Où tourne-t-il ? | Sur le PC (processeur, sans carte graphique) | Serveurs de Groq, aux États-Unis |
| Coût | 0 € | 0 € (offre gratuite, sans carte bancaire) |
| Limites | La vitesse du PC | **100 requêtes par jour, 8 000 jetons par minute** (lues dans les en-têtes des réponses de Groq le 24/12/2026, pour ce compte) |
| Usage prévu | Travail local, évaluation | La démo en ligne |

Une question utilise **2 ou 3 appels** au modèle (analyser, vérifier, répondre), donc
l'offre gratuite de Groq permet **environ 33 à 50 questions par jour**. Avec 8 000 jetons
par minute et environ 2 000 à 3 000 jetons par question, c'est **environ 3 questions par
minute** au plus. Si la limite est atteinte, le code attend le temps indiqué par Groq
(`retry-after`) et réessaie 2 fois.

⚠️ La page publique de Groq présente ces chiffres comme les limites « de base du plan
Developer ». Je les ai donc vérifiées sur le compte lui-même. Elles peuvent changer.

### Créer les clés (à faire soi-même, elles vont dans `.env`, jamais sur GitHub)

- **Groq** : https://console.groq.com/keys → **Create API Key** → coller la clé après
  `GROQ_CLE_API=`.
- **Langfuse** : https://cloud.langfuse.com (région Europe) → créer un projet →
  **Settings** → **API Keys** → **Create new API keys** → coller la clé publique après
  `LANGFUSE_PUBLIC_KEY=` et la clé secrète après `LANGFUSE_SECRET_KEY=`.

## 5. Les premiers essais (pas encore l'évaluation)

> Ce sont **4 questions** testées une par une. Les articles cités ont été relus pour contrôler
> les réponses, mais ça ne remplace pas l'évaluation de l'étape 9 (60 questions vérifiées).

| Question | Résultat | Ollama | Groq |
|---|---|---|---|
| Durée du préavis de démission d'un cadre | « 3 mois », art. 4.2 cité avec son lien. Fidèle. Groq a oublié une précision (inaptitude « d'origine non professionnelle »). | 158 s | 23 s |
| Montant du salaire minimum | Refus « salaires » + lien Légifrance | 13 s | non testé |
| « Mme Martin… licencier un délégué syndical protégé » | Nom masqué. Refus « pas assez d'informations » : la procédure est dans le Code du travail. 3 articles proches montrés. | 108 s | 8 s |
| « Un salarié peut-il travailler depuis chez lui ? » | Ollama : art. 15 (suivi du temps), pas le plus utile, 2 phrases sans citation. Groq : **art. 2 « Mise en place du télétravail »**, fidèle, mais il a oublié la condition « à défaut d'accord d'entreprise » pour la consultation du CSE. | 176 s | 9 s |
| Congés pour un mariage (via l'API) | « 4 jours ouvrés », art. 5.7. Fidèle. | – | 10 s |

Ce qu'on retient :
- **Groq est 10 à 20 fois plus rapide** sur ce PC, et ses réponses citent mieux.
- Le défaut principal : une **condition oubliée** dans un résumé. C'est pour ça que chaque
  réponse donne le lien de l'article à vérifier.
- La première question est plus lente : son étape « chercher » a pris 15 s, contre 4 à 5 s
  ensuite. Raison probable (non mesurée) : Ollama doit d'abord charger le modèle qui
  transforme la question en vecteur.

## 6. Le suivi avec Langfuse

Code : [src/suivi.py](../src/suivi.py). Compte gratuit **Hobby**, région **Europe**
(`https://cloud.langfuse.com`) : 50 000 unités par mois, données gardées 30 jours.

Chaque question crée une **trace** avec ses étapes : analyser, chercher, vérifier,
répondre. On y voit pour chacune la durée, le modèle et les jetons. Sans clés Langfuse
dans `.env`, le suivi est simplement désactivé.

Vérifié le 24/12/2026 : sur les 3 traces envoyées, 14 étapes enregistrées. Le mot
« Martin » n'apparaît **nulle part**, seul « [MASQUÉ] » a été reçu. Tout ce qui part vers
Langfuse repasse en plus par le masquage (`mask=masquer_pour_langfuse`).

## 7. L'API

Code : [src/api.py](../src/api.py), avec **FastAPI**.

```powershell
.venv\Scripts\python.exe -m uvicorn api:app --app-dir src --port 8000
```

| Adresse | Rôle |
|---|---|
| `GET /sante` | Dit si le service marche, la date des données et le modèle utilisé. |
| `POST /question` | Reçoit `{"question": "...", "type_recherche": "hybride"}` et renvoie la réponse, les sources, les avertissements, les durées et les jetons. |
| `GET /docs` | Page de test automatique créée par FastAPI. |

Une question de moins de 3 ou de plus de 1 000 caractères est refusée (code 422).

## 8. Les tests

| Fichier | Tests | Ce qu'il vérifie |
|---|---|---|
| [tests/test_masquage.py](../tests/test_masquage.py) | 21 | e-mails, téléphones, noms… masqués ; mots du droit gardés |
| [tests/test_assistant.py](../tests/test_assistant.py) | 9 | le parcours complet avec un **faux modèle** : réponse, refus, sources, avertissements |
| [tests/test_api.py](../tests/test_api.py) | 5 | les adresses de l'API, les erreurs, la question jamais renvoyée dans une erreur |

Avec les étapes 6 et 7 : **65 tests, tous passent**.

## Petit lexique

| Mot | Sens simple |
|---|---|
| **LangGraph** | Outil pour écrire un programme en étapes reliées par des flèches, avec des embranchements (répondre ou refuser). |
| **API** | Une porte d'entrée pour qu'un autre programme (l'interface de l'étape 10) pose des questions à l'assistant. |
| **Jeton** | Un morceau de mot. Les modèles comptent leur travail et leurs limites en jetons. |
| **Trace** | L'enregistrement de tout ce qui s'est passé pour une question : étapes, durées, jetons. |
| **Masquer** | Remplacer une donnée personnelle par `[MASQUÉ]`. |
| **Hors champ** | Une question à laquelle l'outil a choisi de ne pas répondre en V1. |
| **Faux modèle** | Un petit morceau de code qui imite le modèle dans les tests, pour tester vite et sans Internet. |
