-- Hastakshar initial schema (PostgreSQL 16 + pgvector)

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE artisans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    phone TEXT NOT NULL UNIQUE,
    name_native TEXT,
    name_en TEXT,
    locale TEXT NOT NULL DEFAULT 'hi-IN',
    village TEXT,
    cluster TEXT,
    cluster_native TEXT,
    craft TEXT,
    looms INTEGER NOT NULL DEFAULT 1 CHECK (looms > 0),
    days_per_piece_default INTEGER NOT NULL DEFAULT 5 CHECK (days_per_piece_default > 0),
    wage_rate_inr_hr NUMERIC(10, 2) NOT NULL DEFAULT 75.00 CHECK (wage_rate_inr_hr >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE pieces (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE RESTRICT,
    stage TEXT NOT NULL DEFAULT 'DRAFT' CHECK (
        stage IN (
            'DRAFT',
            'PHOTOS_OK',
            'STORY_OK',
            'LISTING_OK',
            'PRICED',
            'APPROVED',
            'PUBLISHED',
            'SOLD'
        )
    ),
    title TEXT,
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,
    claims JSONB NOT NULL DEFAULT '[]'::jsonb,
    truth_lock_passed BOOLEAN NOT NULL DEFAULT FALSE,
    photos JSONB NOT NULL DEFAULT '[]'::jsonb,
    story_native TEXT,
    story_en TEXT,
    craft_terms TEXT[] NOT NULL DEFAULT '{}'::text[],
    cost_inputs JSONB NOT NULL DEFAULT '{}'::jsonb,
    cost_floor_inr NUMERIC(12, 2) CHECK (cost_floor_inr IS NULL OR cost_floor_inr >= 0),
    market_band JSONB NOT NULL DEFAULT '{}'::jsonb,
    price_inr NUMERIC(12, 2) CHECK (price_inr IS NULL OR price_inr >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_pieces_artisan_id ON pieces (artisan_id);
CREATE INDEX idx_pieces_stage ON pieces (stage);

CREATE TABLE inquiries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    piece_id UUID NOT NULL REFERENCES pieces(id) ON DELETE RESTRICT,
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE RESTRICT,
    buyer TEXT NOT NULL,
    qty INTEGER NOT NULL CHECK (qty > 0),
    offered_price_inr NUMERIC(12, 2) NOT NULL CHECK (offered_price_inr >= 0),
    requested_days INTEGER NOT NULL CHECK (requested_days > 0),
    capacity_audit JSONB NOT NULL DEFAULT '{}'::jsonb,
    counter_offer JSONB,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (
        status IN ('PENDING', 'COUNTER_PROPOSED', 'APPROVED', 'REJECTED', 'EXPIRED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_inquiries_artisan_id ON inquiries (artisan_id);
CREATE INDEX idx_inquiries_piece_id ON inquiries (piece_id);

CREATE TABLE proposals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE RESTRICT,
    piece_id UUID REFERENCES pieces(id) ON DELETE RESTRICT,
    inquiry_id UUID REFERENCES inquiries(id) ON DELETE RESTRICT,
    kind TEXT NOT NULL CHECK (
        kind IN ('price', 'publish', 'counter_offer', 'order_accept', 'deadline')
    ),
    payload JSONB NOT NULL,
    payload_hash TEXT NOT NULL,
    spoken_summary TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'approved', 'rejected', 'expired')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at TIMESTAMPTZ
);
CREATE INDEX idx_proposals_artisan_id ON proposals (artisan_id);
CREATE INDEX idx_proposals_piece_id ON proposals (piece_id);
CREATE UNIQUE INDEX idx_proposals_one_pending_per_artisan
    ON proposals (artisan_id)
    WHERE status = 'pending';

CREATE TABLE approvals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE RESTRICT,
    proposal_id UUID NOT NULL REFERENCES proposals(id) ON DELETE RESTRICT,
    payload_hash TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('HAAN', 'NA', 'UNCLEAR')),
    utterance_native TEXT,
    audio_key TEXT,
    channel TEXT NOT NULL DEFAULT 'voice' CHECK (
        channel IN ('voice', 'button', 'pwa', 'whatsapp')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_approvals_artisan_id ON approvals (artisan_id);
CREATE INDEX idx_approvals_proposal_id ON approvals (proposal_id);

CREATE TABLE orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    piece_id UUID NOT NULL REFERENCES pieces(id) ON DELETE RESTRICT,
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE RESTRICT,
    buyer TEXT NOT NULL,
    amount_inr NUMERIC(12, 2) NOT NULL CHECK (amount_inr >= 0),
    channel TEXT NOT NULL DEFAULT 'storefront',
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (
        status IN ('PENDING', 'ACCEPTED', 'DISPATCHED', 'DELIVERED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_orders_artisan_id ON orders (artisan_id);
CREATE INDEX idx_orders_piece_id ON orders (piece_id);

CREATE TABLE provenance (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    piece_id UUID NOT NULL REFERENCES pieces(id) ON DELETE RESTRICT,
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE RESTRICT,
    record JSONB NOT NULL,
    signature TEXT NOT NULL,
    key_id TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_provenance_artisan_id ON provenance (artisan_id);
CREATE INDEX idx_provenance_piece_id ON provenance (piece_id);

CREATE TABLE comparables (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    craft TEXT NOT NULL,
    material TEXT NOT NULL,
    size TEXT,
    price_inr NUMERIC(12, 2) NOT NULL CHECK (price_inr >= 0),
    source TEXT NOT NULL DEFAULT 'ondc-seed',
    embedding vector(384),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_comparables_craft_material ON comparables (craft, material);

CREATE TABLE sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE CASCADE,
    active_piece_id UUID REFERENCES pieces(id) ON DELETE SET NULL,
    locale TEXT NOT NULL DEFAULT 'hi-IN',
    channel TEXT NOT NULL DEFAULT 'pwa',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_sessions_artisan_id ON sessions (artisan_id);

CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content_native TEXT NOT NULL,
    content_en TEXT,
    locale TEXT NOT NULL DEFAULT 'hi-IN',
    agent_name TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_messages_artisan_id ON messages (artisan_id);
CREATE INDEX idx_messages_session_created ON messages (session_id, created_at DESC);

CREATE TABLE artisan_memories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE CASCADE,
    piece_id UUID REFERENCES pieces(id) ON DELETE SET NULL,
    summary_native TEXT,
    summary_en TEXT NOT NULL,
    craft_terms TEXT[] NOT NULL DEFAULT '{}'::text[],
    embedding vector(384),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_artisan_memories_artisan_id ON artisan_memories (artisan_id);

CREATE TABLE agent_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE CASCADE,
    session_id UUID REFERENCES sessions(id) ON DELETE SET NULL,
    piece_id UUID REFERENCES pieces(id) ON DELETE SET NULL,
    agent_name TEXT NOT NULL,
    latency_ms INTEGER CHECK (latency_ms IS NULL OR latency_ms >= 0),
    tokens INTEGER CHECK (tokens IS NULL OR tokens >= 0),
    input_text TEXT,
    output_text TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_agent_events_artisan_id ON agent_events (artisan_id);
CREATE INDEX idx_agent_events_session_created ON agent_events (session_id, created_at DESC);

CREATE TABLE qr_scans (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    piece_id UUID NOT NULL REFERENCES pieces(id) ON DELETE CASCADE,
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE CASCADE,
    scanned_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_qr_scans_artisan_id ON qr_scans (artisan_id);
CREATE INDEX idx_qr_scans_piece_id ON qr_scans (piece_id);

CREATE OR REPLACE FUNCTION prevent_mutation_append_only()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION '% is append-only: % is not permitted', TG_TABLE_NAME, TG_OP;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_approvals_append_only
    BEFORE UPDATE OR DELETE ON approvals
    FOR EACH ROW
    EXECUTE FUNCTION prevent_mutation_append_only();

CREATE TRIGGER trg_provenance_append_only
    BEFORE UPDATE OR DELETE ON provenance
    FOR EACH ROW
    EXECUTE FUNCTION prevent_mutation_append_only();
