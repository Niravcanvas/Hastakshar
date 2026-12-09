-- Hastakshar integrity constraints & forward-only order triggers (PostgreSQL 16)

-- (a) Forward-only orders: forbid DELETE, forbid updates once DELIVERED, forbid field mutation
CREATE OR REPLACE FUNCTION enforce_orders_forward_only()
RETURNS TRIGGER AS $$
DECLARE
    old_rank INTEGER;
    new_rank INTEGER;
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'orders: DELETE is not permitted';
    END IF;

    IF OLD.status = 'DELIVERED' THEN
        RAISE EXCEPTION 'orders: DELIVERED order cannot be updated';
    END IF;

    IF NEW.id IS DISTINCT FROM OLD.id
       OR NEW.piece_id IS DISTINCT FROM OLD.piece_id
       OR NEW.artisan_id IS DISTINCT FROM OLD.artisan_id
       OR NEW.buyer IS DISTINCT FROM OLD.buyer
       OR NEW.amount_inr IS DISTINCT FROM OLD.amount_inr
       OR NEW.channel IS DISTINCT FROM OLD.channel
       OR NEW.created_at IS DISTINCT FROM OLD.created_at THEN
        RAISE EXCEPTION 'orders: immutable order fields cannot be modified';
    END IF;

    old_rank := CASE OLD.status
        WHEN 'PENDING' THEN 0
        WHEN 'ACCEPTED' THEN 1
        WHEN 'DISPATCHED' THEN 2
        WHEN 'DELIVERED' THEN 3
        ELSE -1
    END;

    new_rank := CASE NEW.status
        WHEN 'PENDING' THEN 0
        WHEN 'ACCEPTED' THEN 1
        WHEN 'DISPATCHED' THEN 2
        WHEN 'DELIVERED' THEN 3
        ELSE -1
    END;

    IF old_rank < 0 OR new_rank < 0 OR (new_rank <> old_rank AND new_rank <> old_rank + 1) THEN
        RAISE EXCEPTION
            'orders: backward or skipped status change is not permitted (% -> %)',
            OLD.status,
            NEW.status;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_orders_forward_only ON orders;
CREATE TRIGGER trg_orders_forward_only
    BEFORE UPDATE OR DELETE ON orders
    FOR EACH ROW
    EXECUTE FUNCTION enforce_orders_forward_only();

-- (b) Cross-artisan composite integrity
ALTER TABLE pieces
    ADD CONSTRAINT uq_pieces_id_artisan UNIQUE (id, artisan_id);

ALTER TABLE inquiries
    ADD CONSTRAINT uq_inquiries_id_artisan UNIQUE (id, artisan_id);

ALTER TABLE proposals
    ADD CONSTRAINT uq_proposals_id_artisan UNIQUE (id, artisan_id);

ALTER TABLE sessions
    ADD CONSTRAINT uq_sessions_id_artisan UNIQUE (id, artisan_id);

ALTER TABLE inquiries
    DROP CONSTRAINT inquiries_piece_id_fkey,
    ADD CONSTRAINT inquiries_piece_id_artisan_fkey
        FOREIGN KEY (piece_id, artisan_id)
        REFERENCES pieces (id, artisan_id)
        ON DELETE RESTRICT;

ALTER TABLE proposals
    DROP CONSTRAINT proposals_piece_id_fkey,
    DROP CONSTRAINT proposals_inquiry_id_fkey,
    ADD CONSTRAINT proposals_piece_id_artisan_fkey
        FOREIGN KEY (piece_id, artisan_id)
        REFERENCES pieces (id, artisan_id)
        MATCH SIMPLE
        ON DELETE RESTRICT,
    ADD CONSTRAINT proposals_inquiry_id_artisan_fkey
        FOREIGN KEY (inquiry_id, artisan_id)
        REFERENCES inquiries (id, artisan_id)
        MATCH SIMPLE
        ON DELETE RESTRICT;

ALTER TABLE approvals
    DROP CONSTRAINT approvals_proposal_id_fkey,
    ADD CONSTRAINT approvals_proposal_id_artisan_fkey
        FOREIGN KEY (proposal_id, artisan_id)
        REFERENCES proposals (id, artisan_id)
        ON DELETE RESTRICT;

ALTER TABLE orders
    DROP CONSTRAINT orders_piece_id_fkey,
    ADD CONSTRAINT orders_piece_id_artisan_fkey
        FOREIGN KEY (piece_id, artisan_id)
        REFERENCES pieces (id, artisan_id)
        ON DELETE RESTRICT;

ALTER TABLE provenance
    DROP CONSTRAINT provenance_piece_id_fkey,
    ADD CONSTRAINT provenance_piece_id_artisan_fkey
        FOREIGN KEY (piece_id, artisan_id)
        REFERENCES pieces (id, artisan_id)
        ON DELETE RESTRICT;

ALTER TABLE sessions
    DROP CONSTRAINT sessions_active_piece_id_fkey,
    ADD CONSTRAINT sessions_active_piece_id_artisan_fkey
        FOREIGN KEY (active_piece_id, artisan_id)
        REFERENCES pieces (id, artisan_id)
        MATCH SIMPLE
        ON DELETE SET NULL (active_piece_id);

ALTER TABLE messages
    DROP CONSTRAINT messages_session_id_fkey,
    ADD CONSTRAINT messages_session_id_artisan_fkey
        FOREIGN KEY (session_id, artisan_id)
        REFERENCES sessions (id, artisan_id)
        ON DELETE CASCADE;

ALTER TABLE artisan_memories
    DROP CONSTRAINT artisan_memories_piece_id_fkey,
    ADD CONSTRAINT artisan_memories_piece_id_artisan_fkey
        FOREIGN KEY (piece_id, artisan_id)
        REFERENCES pieces (id, artisan_id)
        MATCH SIMPLE
        ON DELETE SET NULL (piece_id);

ALTER TABLE agent_events
    DROP CONSTRAINT agent_events_session_id_fkey,
    DROP CONSTRAINT agent_events_piece_id_fkey,
    ADD CONSTRAINT agent_events_session_id_artisan_fkey
        FOREIGN KEY (session_id, artisan_id)
        REFERENCES sessions (id, artisan_id)
        MATCH SIMPLE
        ON DELETE SET NULL (session_id),
    ADD CONSTRAINT agent_events_piece_id_artisan_fkey
        FOREIGN KEY (piece_id, artisan_id)
        REFERENCES pieces (id, artisan_id)
        MATCH SIMPLE
        ON DELETE SET NULL (piece_id);

ALTER TABLE qr_scans
    DROP CONSTRAINT qr_scans_piece_id_fkey,
    ADD CONSTRAINT qr_scans_piece_id_artisan_fkey
        FOREIGN KEY (piece_id, artisan_id)
        REFERENCES pieces (id, artisan_id)
        ON DELETE CASCADE;

-- (c) Block TRUNCATE on append-only tables
DROP TRIGGER IF EXISTS trg_approvals_no_truncate ON approvals;
CREATE TRIGGER trg_approvals_no_truncate
    BEFORE TRUNCATE ON approvals
    FOR EACH STATEMENT
    EXECUTE FUNCTION prevent_mutation_append_only();

DROP TRIGGER IF EXISTS trg_provenance_no_truncate ON provenance;
CREATE TRIGGER trg_provenance_no_truncate
    BEFORE TRUNCATE ON provenance
    FOR EACH STATEMENT
    EXECUTE FUNCTION prevent_mutation_append_only();

-- (d) Skipped: approvals.payload_hash is already TEXT NOT NULL in 0001_init.sql.
