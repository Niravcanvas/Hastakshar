-- Hastakshar WhatsApp Cloud API inbound message deduplication and proposal delivery tracking

CREATE TABLE whatsapp_inbound_messages (
    message_id TEXT PRIMARY KEY,
    artisan_id UUID REFERENCES artisans(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_whatsapp_inbound_messages_artisan_id
    ON whatsapp_inbound_messages (artisan_id)
    WHERE artisan_id IS NOT NULL;

CREATE TABLE whatsapp_proposal_deliveries (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE CASCADE,
    proposal_id UUID NOT NULL,
    payload_hash TEXT NOT NULL,
    wa_message_id TEXT,
    delivered_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT whatsapp_proposal_deliveries_proposal_artisan_fkey
        FOREIGN KEY (proposal_id, artisan_id)
        REFERENCES proposals (id, artisan_id)
        ON DELETE CASCADE,
    CONSTRAINT uq_whatsapp_proposal_delivery
        UNIQUE (artisan_id, proposal_id, payload_hash)
);

CREATE INDEX idx_whatsapp_proposal_deliveries_artisan_id
    ON whatsapp_proposal_deliveries (artisan_id);
