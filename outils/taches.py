"""
La liste des tâches du projet Convention Claire, étape par étape.

Elle est utilisée par outils/creer_taches_github.py pour créer les tâches
("issues") dans GitHub et les ranger dans le tableau GitHub Projects.

Chaque tâche : étape, titre, description, fait (True si déjà terminée).
"""

ETAPES = {
    0: "Préparation",
    1: "Besoin",
    2: "Faisabilité",
    3: "Cahier des charges",
    4: "Architecture",
    5: "Organisation",
    6: "Données",
    7: "Recherche",
    8: "Assistant",
    9: "Évaluation",
    10: "Interface et mise en ligne",
    11: "Documentation",
    99: "Plus tard",
}

TACHES = [
    # --- Déjà faites ---
    (0, "Créer le dépôt, le .gitignore et le .env.example",
     "Dépôt GitHub privé relié au dossier, .gitignore qui bloque données et secrets, premier commit.", True),
    (1, "Rédiger la page besoin",
     "Utilisatrice, problème, objectif, limites : docs/01_besoin.md.", True),
    (2, "Télécharger la base KALI et extraire Syntec",
     "Stock du 08/11/2026. Script src/extraire_convention.py (IDCC 1486) : 1 956 articles.", True),
    (2, "Vérifier la licence, la qualité et les dates des articles",
     "Licence Ouverte, règle « en vigueur » (1 129 articles), lien Légifrance vérifié : "
     "src/analyser_convention.py et docs/02_faisabilite.md.", True),
    (3, "Rédiger le cahier des charges",
     "Besoins D, R, A, P, I, E et objectifs chiffrés : docs/03_cahier_des_charges.md.", True),
    (4, "Rédiger l'architecture et choisir le modèle d'IA",
     "Schéma, rôle des outils, option C (Ollama + Groq) : docs/04_architecture.md.", True),
    (5, "Créer la liste des tâches dans GitHub Projects",
     "Tâches créées par outils/creer_taches_github.py, page docs/05_organisation.md.", True),

    # --- Étape 6 : données ---
    (6, "Lancer PostgreSQL + pgvector avec Docker",
     "Fichier docker-compose.yml, mot de passe lu dans .env (besoin D5).", False),
    (6, "Créer les tables de la base",
     "Articles (identifiant, numéro, titres, état, dates, lien) et morceaux (texte, mots-clés, vecteur).", False),
    (6, "Nettoyer les articles Syntec",
     "Règle « en vigueur » de l'étape 2, articles vides écartés, HTML et tableaux en texte lisible (D2, D4).", False),
    (6, "Découper les articles longs en morceaux",
     "Les 23 articles de plus de 8 000 caractères, sans couper au milieu d'une phrase (D4).", False),
    (6, "Calculer les vecteurs avec bge-m3 et remplir la base",
     "Vecteurs calculés en local avec Ollama, chargement dans PostgreSQL.", False),
    (6, "Tester le nettoyage",
     "Tests automatiques : aucun article abrogé, aucun texte vide, liens bien formés.", False),
    (6, "Appliquer les mises à jour quotidiennes de KALI (souhaitable)",
     "Fichiers publiés après le stock du 08/11/2026, puis afficher la date des données (D6, D7).", False),

    # --- Étape 7 : recherche ---
    (7, "Recherche par mots-clés",
     "Recherche plein texte de PostgreSQL, configuration française (R1).", False),
    (7, "Recherche par le sens",
     "Vecteur de la question, articles les plus proches avec pgvector (R2).", False),
    (7, "Recherche hybride",
     "Fusion des deux classements par Reciprocal Rank Fusion, type de recherche au choix (R3, R4).", False),
    (7, "Premier essai sur quelques questions",
     "Comparer à l'œil les 3 recherches sur une dizaine de questions.", False),

    # --- Étape 8 : assistant ---
    (8, "Masquer les données personnelles des questions",
     "Noms, e-mails, téléphones, numéros de sécurité sociale remplacés par [MASQUÉ], avec tests (P1, P2).", False),
    (8, "Se connecter aux modèles Ollama et Groq",
     "Un seul réglage LLM_FOURNISSEUR dans .env. Compte Groq et clé créés par toi.", False),
    (8, "Construire l'assistant avec LangGraph",
     "Étapes : masquer, chercher, vérifier, puis répondre ou refuser (A2, A3, A6).", False),
    (8, "Rédiger la réponse avec ses sources",
     "Article exact, lien Légifrance, mention « non étendu », avertissement juridique, source DILA (A4, A5, A7, A8).", False),
    (8, "Suivre l'assistant avec Langfuse",
     "Offre gratuite Hobby, région Europe, question masquée seulement. Compte et clés créés par toi.", False),
    (8, "Créer l'API FastAPI",
     "Adresse /question qui renvoie la réponse et les articles cités (I2).", False),

    # --- Étape 9 : évaluation ---
    (9, "Préparer les 60 questions de test",
     "Dont 15 sans réponse dans la convention. Réponses et articles attendus vérifiés par toi (E1, E2).", False),
    (9, "Écrire le script d'évaluation",
     "Bons articles trouvés, réponses fidèles, bons refus, temps, coût (E3).", False),
    (9, "Comparer les 3 recherches et les 2 modèles",
     "Mots-clés, sens, hybride ; Ollama et Groq. Résultats dans docs/09_evaluation.md (E4).", False),
    (9, "Lancer les tests avec GitHub Actions",
     "Tests automatiques à chaque git push (I5).", False),

    # --- Étape 10 : interface et mise en ligne ---
    (10, "Créer l'interface Gradio",
     "Question, réponse, articles cités, avertissement, message « pas d'information personnelle » (I1, P3).", False),
    (10, "Mettre l'application dans Docker",
     "Dockerfile de l'API et de l'interface, lancement avec une seule commande (I4).", False),
    (10, "Trouver un hébergement gratuit et le vérifier",
     "Pour l'application et la base. Hugging Face demande maintenant un plan payant pour Gradio et Docker.", False),
    (10, "Publier la démo",
     "Démo gratuite accessible par un lien, avec Groq (I3).", False),

    # --- Étape 11 : documentation ---
    (11, "Écrire le README final",
     "Captures, résultats de l'évaluation, limites, sources DILA, avertissement juridique.", False),

    # --- Plus tard : seulement quand Syntec fonctionne bien ---
    (99, "Ajouter la convention des hôtels-cafés-restaurants (IDCC 1979)",
     "Même script d'extraction, puis évaluation dédiée.", False),
    (99, "Ajouter la convention du commerce alimentaire (IDCC 2216)",
     "Même script d'extraction, puis évaluation dédiée.", False),
]
