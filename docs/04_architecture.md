# Étape 4 : l'architecture

## 1. Le schéma

Deux parties : la **préparation** (lancée une fois, puis à chaque mise à jour
des textes) et la **réponse à une question** (à chaque question).

```mermaid
flowchart TB
    subgraph PREP["Préparation (une fois)"]
        K["Base KALI<br/>(archive DILA)"] --> E["Extraction<br/>Syntec seulement"]
        E --> N["Nettoyage + découpage<br/>articles en vigueur"]
        N --> V["Vecteurs<br/>(modèle bge-m3, local)"]
    end

    V --> DB[("PostgreSQL + pgvector<br/>articles, mots-clés, vecteurs")]

    subgraph Q["Réponse à une question"]
        U["Interface Gradio"] --> API["API FastAPI"]
        API --> G1
        subgraph LG["Assistant LangGraph"]
            G1["1. Masquer les<br/>données personnelles"] --> G2["2. Chercher<br/>mots-clés / sens / hybride"]
            G2 --> G3{"3. Vérifier :<br/>les articles<br/>répondent-ils ?"}
            G3 -- oui --> G4["4. Répondre<br/>+ article + lien Légifrance"]
            G3 -- non --> G5["4. Refuser<br/>poliment"]
        end
    end

    G2 <--> DB
    G3 -. "modèle d'IA" .-> LLM["Modèle d'IA<br/>(choix ci-dessous)"]
    G4 -.-> LLM
    LG -. "question masquée,<br/>temps, jetons" .-> LF["Langfuse<br/>(suivi)"]
```

Tout tourne dans **Docker** : une boîte pour PostgreSQL, une pour l'API et
l'interface. **GitHub Actions** lance les tests à chaque `git push`.

## 2. Le rôle de chaque outil

| Outil | Rôle dans le projet | Pourquoi lui |
|---|---|---|
| **Python** | Langage de tout le projet. | Le standard en data et IA. |
| **PostgreSQL** | Range les articles et leurs informations (état, dates, lien). Fait aussi la **recherche par mots-clés** en français (fonction « recherche plein texte » intégrée). | Une seule base pour tout, gratuite, très utilisée en entreprise. |
| **pgvector** | Extension de PostgreSQL qui range les **vecteurs** et trouve les plus proches : c'est la **recherche par le sens**. | Évite une deuxième base de données. |
| **bge-m3** (via Ollama) | Transforme un texte en vecteur de 1 024 nombres. Deux textes au sens proche ont des vecteurs proches. | Gratuit, local, multilingue (comprend le français), déjà installé. |
| **LangGraph** | Organise l'assistant en **étapes reliées** (masquer → chercher → vérifier → répondre ou refuser). | Rend le chemin visible et testable, avec la possibilité de refuser. |
| **Modèle d'IA** | Vérifie si les articles répondent, puis rédige la réponse. | Voir la partie 3. |
| **FastAPI** | Crée l'**API** : une adresse (`/question`) qu'un programme peut appeler. | Simple, rapide, documentation automatique. |
| **Gradio** | La page web : zone de question, réponse, articles cités, avertissement. | Une interface en quelques lignes de Python. |
| **Langfuse** | Enregistre ce que fait l'assistant : étapes, temps, nombre de jetons. Seulement la question **masquée**. | Gratuit (offre Hobby), région Europe, masquage prévu dans son outil Python. |
| **Docker** | Met chaque partie dans une boîte qui marche pareil partout. | On lance tout avec une seule commande. |
| **GitHub Actions** | Lance les tests automatiquement sur GitHub. | Détecte une erreur avant qu'elle n'arrive dans la démo. |

**Recherche hybride** : on lance les deux recherches, puis on fusionne les deux
classements. Un article bien classé dans les deux listes passe devant. La
méthode s'appelle *Reciprocal Rank Fusion* (fusion par le rang) : chaque
article reçoit des points selon sa place dans chaque liste.

## 3. Le choix du modèle d'IA

### Ce qui a été vérifié sur les pages officielles (23/12/2026)

| Service | Ce que dit la page officielle | Utilisable ? |
|---|---|---|
| **Google Gemini** (offre gratuite) | Les conditions disent : seuls les services **payants** peuvent être utilisés pour des applications ouvertes à des utilisateurs de l'Espace économique européen, de la Suisse ou du Royaume-Uni. Elles disent aussi de ne pas envoyer d'informations personnelles aux services gratuits. | ❌ Non : la démo vise des utilisatrices en France. |
| **Mistral** (offre gratuite) | La page des limites dit que le mode gratuit ne comprend **aucun usage de l'API** : les appels échouent tant qu'on ne paie pas. | ❌ Non : payant. |
| **Groq** (offre gratuite) | Il existe une offre gratuite (« Free Plan »). Par défaut, Groq **ne garde pas** les questions ni les réponses. Les serveurs sont **aux États-Unis**. Le tableau lisible sur la page est celui de l'offre « Developer » : par exemple, pour `openai/gpt-oss-120b`, 10 requêtes par minute et **100 requêtes par jour**. Les limites exactes de l'offre gratuite s'affichent dans ton compte. | ✅ Oui, avec des limites à vérifier dans ton compte. |
| **Ollama** (local) | Gratuit, tout reste sur ton ordinateur, aucune limite d'usage. | ✅ Oui. |

Je n'ai trouvé sur les pages de Groq **aucune phrase claire** qui dit si les
questions envoyées servent à entraîner leurs modèles. Je ne peux donc pas
l'affirmer dans un sens ou dans l'autre.

### Ce qui a été mesuré sur ton ordinateur

Ton PC : 16 Go de mémoire, processeur Intel i5-13420H, **pas de carte
graphique dédiée** (le modèle tourne donc sur le processeur, plus lentement).

Test fait avec 4 vrais articles Syntec (570 jetons à lire) et une réponse de
3 phrases :

| Modèle (Ollama) | Temps total | Vitesse d'écriture |
|---|---|---|
| qwen2.5:1.5b (petit) | 10,0 s | 22,1 jetons/s |
| qwen2.5:7b (moyen) | 46,5 s | 5,9 jetons/s |
| bge-m3 (vecteurs) | 50 articles en 32,6 s | — |

Un **jeton** est un morceau de mot (environ ¾ d'un mot en moyenne). Une vraie
question demandera plus de texte à lire (5 articles ou plus), et l'assistant
appelle le modèle **deux fois** (vérifier, puis répondre). Le temps réel sera
donc **plus long** que ce test. Il sera mesuré à l'étape 9.

### Les options

| | A. Groq (en ligne) | B. Ollama (local) | C. Les deux (un réglage dans `.env`) |
|---|---|---|---|
| Coût | 0 € | 0 € | 0 € |
| Vitesse | pas encore mesurée | lent sur ton PC (mesuré) | les deux, comparés à l'étape 9 |
| Qualité attendue | grands modèles (ex. 120 milliards de paramètres) | petits modèles (1,5 à 7 milliards) | comparée à l'étape 9 |
| Vie privée | la question part aux États-Unis (masquée) | rien ne sort de ton PC | selon le réglage |
| Limites | environ 100 requêtes par jour à vérifier : l'évaluation (60 questions × 2 appels) prendra 2 jours | aucune | — |
| Démo en ligne | possible | impossible sur un hébergement gratuit | Groq pour la démo |
| Ce que tu dois faire | créer un compte Groq et mettre la clé dans `.env` | rien | les deux |

Dans tous les cas, les **vecteurs** sont calculés en local avec bge-m3 : les
textes de la convention ne quittent pas ton PC pour cette partie.

### Décision (choisie le 23/12/2026)

**Option C : les deux, avec un seul réglage dans `.env`** (`LLM_FOURNISSEUR`).

- **Ollama** (`qwen2.5:7b`, déjà installé) pour travailler en local, sans limite.
- **Groq** (`openai/gpt-oss-120b`, présent sur la page des limites) pour la démo
  en ligne. Ses limites gratuites exactes seront relevées dans le compte Groq.
- L'étape 9 comparera les deux modèles sur les mêmes 60 questions (qualité,
  temps, coût), en plus des 3 types de recherche.
- Le code de l'assistant ne dépend pas du fournisseur : changer de modèle ne
  demande de modifier que le fichier `.env`.

## 4. Un risque repéré pour la mise en ligne (étape 10)

La documentation de Hugging Face dit maintenant : *« creating a Space that runs
on compute (Gradio or Docker) requires a paid plan »*. Autrement dit, héberger
une application Gradio ou Docker demande un abonnement payant. Les comptes
gratuits peuvent encore héberger 2 applications Gradio sur « ZeroGPU », mais
sans PostgreSQL. Il faudra donc chercher un autre hébergement gratuit à
l'étape 10, pour l'application et pour la base de données. Rien n'est encore
vérifié pour ces autres hébergeurs.

## 5. Sources (lues le 23/12/2026)

- Groq, limites : <https://console.groq.com/docs/rate-limits>
- Groq, données : <https://console.groq.com/docs/your-data>
- Mistral, limites : <https://docs.mistral.ai/admin/billing-usage/usage-limits>
- Google, conditions de l'API Gemini : <https://aistudio.google.com/docs/terms>
- Langfuse, prix et régions : <https://langfuse.com/pricing>, <https://langfuse.com/security/data-regions>
- Langfuse, masquage : <https://langfuse.com/docs/observability/features/masking>
- Hugging Face Spaces : <https://huggingface.co/docs/hub/spaces-overview>, <https://huggingface.co/docs/hub/spaces-gpus>

## Petit lexique

| Mot | Sens simple |
|---|---|
| **Architecture** | Le plan du système : les morceaux et comment ils se parlent. |
| **Vecteur** | Une liste de nombres qui représente le sens d'un texte. |
| **Jeton** | Un morceau de mot : l'unité que lit et écrit un modèle d'IA. |
| **Paramètres** | Les « réglages » internes d'un modèle. Plus il en a, plus il est capable, et plus il est lourd. |
| **Requête** | Un appel envoyé à un service (ici : une demande au modèle d'IA). |
| **Hébergement** | L'ordinateur en ligne qui fait tourner la démo pour qu'on y accède par un lien. |
| **RAG** | *Retrieval-Augmented Generation* : on cherche d'abord les bons textes, puis le modèle répond à partir d'eux. C'est le principe de cet assistant. |
