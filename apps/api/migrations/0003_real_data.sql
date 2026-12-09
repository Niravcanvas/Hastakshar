-- Hastakshar M1 real data plumbing: fixture flags, comparables provenance, auth & state wages

ALTER TABLE artisans
    ADD COLUMN is_fixture BOOLEAN NOT NULL DEFAULT FALSE;

CREATE INDEX idx_artisans_is_fixture ON artisans (is_fixture);

ALTER TABLE pieces
    ADD COLUMN is_fixture BOOLEAN NOT NULL DEFAULT FALSE;

CREATE INDEX idx_pieces_is_fixture ON pieces (is_fixture);
CREATE INDEX idx_pieces_published_created
    ON pieces (created_at DESC, id DESC)
    WHERE stage = 'PUBLISHED';

ALTER TABLE comparables
    ADD COLUMN source_url TEXT,
    ADD COLUMN observed_at DATE,
    ADD COLUMN imported_by UUID REFERENCES artisans(id) ON DELETE SET NULL,
    ADD COLUMN is_fixture BOOLEAN NOT NULL DEFAULT FALSE;

CREATE INDEX idx_comparables_imported_by
    ON comparables (imported_by)
    WHERE imported_by IS NOT NULL;
CREATE INDEX idx_comparables_is_fixture ON comparables (is_fixture);
CREATE INDEX idx_comparables_craft_material_lower
    ON comparables (LOWER(craft), LOWER(material));

CREATE TABLE otp_challenges (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    phone TEXT NOT NULL,
    code_hash TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    consumed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_otp_challenges_phone_created
    ON otp_challenges (phone, created_at DESC);
CREATE INDEX idx_otp_challenges_expires_unconsumed
    ON otp_challenges (expires_at)
    WHERE consumed_at IS NULL;

CREATE TABLE auth_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    revoked_at TIMESTAMPTZ
);

CREATE INDEX idx_auth_sessions_artisan_id ON auth_sessions (artisan_id);
CREATE INDEX idx_auth_sessions_active_token
    ON auth_sessions (token_hash)
    WHERE revoked_at IS NULL;

CREATE TABLE state_wages (
    state TEXT PRIMARY KEY CHECK (LENGTH(TRIM(state)) > 0),
    skilled_min_wage_inr_hr NUMERIC(8, 2) NOT NULL CHECK (skilled_min_wage_inr_hr >= 0),
    source TEXT NOT NULL,
    observed_at DATE NOT NULL
);
