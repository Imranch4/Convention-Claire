-- ============================================================
-- Plan des tables de Convention Claire.
-- Appliqué automatiquement au premier démarrage de la base (docker compose up).
-- ============================================================

-- pgvector : ranger et comparer des vecteurs (recherche par le sens)
CREATE EXTENSION IF NOT EXISTS vector;
-- unaccent : enlever les accents, pour que « preavis » trouve « préavis »
CREATE EXTENSION IF NOT EXISTS unaccent;

-- Configuration de recherche « francais » : français + sans accents
CREATE TEXT SEARCH CONFIGURATION francais (COPY = french);
ALTER TEXT SEARCH CONFIGURATION francais
    ALTER MAPPING FOR hword, hword_part, word WITH unaccent, french_stem;

-- Un article en vigueur d'une convention collective
CREATE TABLE articles (
    id            TEXT PRIMARY KEY,          -- ex. KALIARTI000047513810
    idcc          TEXT NOT NULL,             -- ex. 1486
    num           TEXT,                      -- numéro de l'article (parfois vide)
    titre         TEXT,                      -- titre de l'article (parfois vide)
    texte_id      TEXT NOT NULL,             -- texte d'origine (KALITEXT…)
    texte_titre   TEXT NOT NULL,             -- ex. « Accord du 15 novembre 2007 relatif au portage salarial »
    texte_nature  TEXT,                      -- Accord, Avenant, Convention collective nationale…
    sections      TEXT,                      -- chemin des titres : « Titre Ier > Chapitre 2 »
    categorie     TEXT NOT NULL,             -- base, attache, salaires, extensions (rubrique du conteneur)
    etat          TEXT NOT NULL,             -- VIGUEUR_ETEN, VIGUEUR_NON_ETEN, VIGUEUR, ou ABROGE (abrogation prévue)
    etendu        BOOLEAN,                   -- TRUE étendu, FALSE non étendu, NULL inconnu ou sans objet
    date_debut    DATE NOT NULL,
    date_fin      DATE NOT NULL,             -- 2999-01-01 : pas de date de fin ; sinon « s'applique jusqu'au … »
    url           TEXT NOT NULL,             -- lien Légifrance
    contenu       TEXT NOT NULL              -- texte propre de l'article
);

-- Un morceau d'article : l'unité que l'on cherche.
-- La plupart des articles tiennent en un seul morceau.
CREATE TABLE morceaux (
    id          SERIAL PRIMARY KEY,
    article_id  TEXT NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    ordre       INTEGER NOT NULL,            -- 1, 2, 3… dans l'article
    texte       TEXT NOT NULL,               -- en-tête (titres) + texte du morceau
    -- Mots-clés : calculés automatiquement par PostgreSQL à partir du texte
    mots_cles   TSVECTOR GENERATED ALWAYS AS (to_tsvector('francais', texte)) STORED,
    vecteur     VECTOR(1024),                -- sens du texte (modèle bge-m3)
    UNIQUE (article_id, ordre)
);

-- Index : des « tables des matières » qui accélèrent les recherches
CREATE INDEX morceaux_mots_cles_idx ON morceaux USING GIN (mots_cles);
CREATE INDEX morceaux_vecteur_idx ON morceaux USING hnsw (vecteur vector_cosine_ops);

-- D'où viennent les données (obligation de la Licence Ouverte)
CREATE TABLE source (
    idcc            TEXT PRIMARY KEY,
    producteur      TEXT NOT NULL,           -- DILA
    url_telechargement TEXT NOT NULL,
    fichiers        TEXT NOT NULL,           -- nom(s) des fichiers utilisés
    date_donnees    DATE NOT NULL,           -- « Textes à jour au … »
    date_chargement TIMESTAMPTZ NOT NULL DEFAULT now()
);
