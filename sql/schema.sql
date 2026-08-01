CREATE TABLE IF NOT EXISTS staging_works (
    id            BIGSERIAL PRIMARY KEY,
    natural_key   TEXT NOT NULL,
    title         TEXT NOT NULL,
    composer_name TEXT NOT NULL,
    composer_mbid TEXT NOT NULL,
    content_hash  TEXT NOT NULL,
    lote_id       INTEGER NOT NULL,
    fetched_at    TIMESTAMPTZ NOT NULL,
    staged_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_staging_works_lote ON staging_works (lote_id);

CREATE TABLE IF NOT EXISTS curated_works (
    id             BIGSERIAL PRIMARY KEY,
    natural_key    TEXT NOT NULL UNIQUE,   -- MusicBrainz work MBID
    title          TEXT NOT NULL,
    composer_name  TEXT NOT NULL,
    composer_mbid  TEXT NOT NULL,
    content_hash   TEXT NOT NULL,
    lote_id        INTEGER NOT NULL,
    first_seen_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS quarantine_works (
    id             BIGSERIAL PRIMARY KEY,
    natural_key    TEXT NOT NULL,
    reason         TEXT NOT NULL,
    detail         TEXT,
    lote_id        INTEGER NOT NULL,
    fetched_at     TIMESTAMPTZ NOT NULL,
    quarantined_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    raw_payload    JSONB,
    UNIQUE (natural_key, reason, lote_id)
);

CREATE TABLE IF NOT EXISTS staging_recordings (
    id                  BIGSERIAL PRIMARY KEY,
    natural_key         TEXT NOT NULL,
    title               TEXT NOT NULL,
    artist_name         TEXT NOT NULL,
    artist_mbid         TEXT NOT NULL,
    work_mbid           TEXT,
    length_ms           INTEGER,
    first_release_date  TEXT,
    content_hash        TEXT NOT NULL,
    lote_id             INTEGER NOT NULL,
    fetched_at          TIMESTAMPTZ NOT NULL,
    staged_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_staging_recordings_lote ON staging_recordings (lote_id);

CREATE TABLE IF NOT EXISTS curated_recordings (
    id                  BIGSERIAL PRIMARY KEY,
    natural_key         TEXT NOT NULL UNIQUE,   -- MusicBrainz recording MBID
    title               TEXT NOT NULL,
    artist_name         TEXT NOT NULL,
    artist_mbid         TEXT NOT NULL,
    work_mbid           TEXT,
    length_ms           INTEGER,
    first_release_date  TEXT,
    content_hash        TEXT NOT NULL,
    lote_id             INTEGER NOT NULL,
    first_seen_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS quarantine_recordings (
    id             BIGSERIAL PRIMARY KEY,
    natural_key    TEXT NOT NULL,
    reason         TEXT NOT NULL,
    detail         TEXT,
    lote_id        INTEGER NOT NULL,
    fetched_at     TIMESTAMPTZ NOT NULL,
    quarantined_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    raw_payload    JSONB,
    UNIQUE (natural_key, reason, lote_id)
);
