# Étape 5 : l'organisation

## 1. Comment le travail est suivi

Chaque tâche du projet est une **issue** GitHub : une fiche avec un titre, une
description et un état (ouverte ou fermée). Toutes les issues sont rangées dans
un tableau **GitHub Projects** nommé « Convention Claire », avec trois colonnes :

| Colonne | Sens |
|---|---|
| **Todo** | à faire |
| **In Progress** | en cours (une seule tâche à la fois, idéalement) |
| **Done** | terminé |

Chaque issue porte une **étiquette** (label) qui indique son étape, par exemple
`étape 7 - Recherche`. L'étiquette `plus tard` regroupe ce qui viendra après la
version 1 : les conventions HCR (IDCC 1979) et commerce alimentaire (IDCC 2216),
à ajouter seulement quand Syntec fonctionne bien.

## 2. La liste des tâches

La liste complète est dans [outils/taches.py](../outils/taches.py) : **35 tâches**,
dont 7 terminées (étapes 0 à 5). Le script
[outils/creer_taches_github.py](../outils/creer_taches_github.py) les crée dans
GitHub. On peut le relancer sans créer de doublon.

| Étape | Tâches |
|---|---|
| 0 à 5 | préparation, besoin, faisabilité (2 tâches), cahier des charges, architecture, organisation : **faites** |
| 6. Données | PostgreSQL + pgvector dans Docker, tables, nettoyage, découpage, vecteurs bge-m3, tests, mises à jour quotidiennes (souhaitable) |
| 7. Recherche | mots-clés, sens, hybride, premier essai |
| 8. Assistant | masquage, connexion Ollama et Groq, graphe LangGraph, réponse avec sources, Langfuse, API FastAPI |
| 9. Évaluation | 60 questions (dont 15 sans réponse), script d'évaluation, comparaison, GitHub Actions |
| 10. Interface et mise en ligne | Gradio, Docker, choix d'un hébergement gratuit, publication |
| 11. Documentation | README final |
| Plus tard | conventions IDCC 1979 et 2216 |

Chaque description renvoie aux besoins du cahier des charges (D1, R3, A6…),
pour savoir quand une tâche est vraiment finie.

## 3. Les habitudes de travail

- **Avant de commencer une tâche**, on la passe dans **In Progress**.
- **Un commit par étape**, quand l'étape fonctionne.
- **Fermer une tâche depuis un commit** : si le message du commit contient
  `Closes #12`, GitHub ferme automatiquement l'issue n° 12 au moment du
  `git push`. Le numéro est affiché sur chaque issue. On peut en mettre
  plusieurs : `Closes #8, closes #9`.
- **Une tâche est terminée** quand le code fonctionne, que le commit est
  poussé et que les besoins du cahier des charges qui la concernent sont
  vérifiés.

## 4. Recréer les tâches (si besoin)

Depuis le dossier du projet, dans le terminal :

```
gh auth login --hostname github.com --git-protocol https --web --scopes project
python outils\creer_taches_github.py --simulation
python outils\creer_taches_github.py
```

La connexion `gh auth login` se fait dans le navigateur. Aucun mot de passe
n'est tapé dans le terminal ni enregistré dans le projet.

Le script est lent : attends le message « Terminé ». Un **verrou** (un petit
fichier `outils/.creation_en_cours`) l'empêche de tourner deux fois en même
temps, ce qui avait créé des doublons sur le projet précédent.

Si `gh` n'est « pas reconnu », recharge le PATH du terminal (ou redémarre VS Code) :

```
$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")
```

## Petit lexique

| Mot | Sens simple |
|---|---|
| **Issue** | Une fiche de tâche sur GitHub, numérotée (#1, #2…). |
| **GitHub Projects** | Un tableau en colonnes pour suivre les issues. |
| **Étiquette (label)** | Un mot-clé coloré collé sur une issue pour la classer. |
| **Verrou** | Un fichier temporaire qui signale « déjà en cours » pour éviter de lancer deux fois la même chose. |
