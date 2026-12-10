-- Hastakshar M4 checkout: Razorpay test-mode checkout records and payment uniqueness

ALTER TABLE orders
    ADD COLUMN razorpay_order_id TEXT,
    ADD COLUMN razorpay_payment_id TEXT;

CREATE UNIQUE INDEX idx_orders_razorpay_order_id
    ON orders (razorpay_order_id)
    WHERE razorpay_order_id IS NOT NULL;

CREATE UNIQUE INDEX idx_orders_razorpay_payment_id
    ON orders (razorpay_payment_id)
    WHERE razorpay_payment_id IS NOT NULL;

CREATE UNIQUE INDEX idx_orders_one_paid_checkout_per_piece
    ON orders (piece_id)
    WHERE razorpay_order_id IS NOT NULL;

CREATE TABLE checkout_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    artisan_id UUID NOT NULL REFERENCES artisans(id) ON DELETE RESTRICT,
    piece_id UUID NOT NULL,
    razorpay_order_id TEXT NOT NULL UNIQUE,
    razorpay_payment_id TEXT UNIQUE,
    buyer_name TEXT NOT NULL,
    buyer_contact TEXT NOT NULL,
    amount_inr NUMERIC(12, 2) NOT NULL CHECK (amount_inr > 0),
    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
    currency TEXT NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    status TEXT NOT NULL DEFAULT 'CREATED' CHECK (
        status IN ('CREATED', 'PAID', 'FAILED')
    ),
    order_id UUID REFERENCES orders(id) ON DELETE RESTRICT,
    paid_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT checkout_orders_piece_id_artisan_fkey
        FOREIGN KEY (piece_id, artisan_id)
        REFERENCES pieces (id, artisan_id)
        ON DELETE RESTRICT
);

CREATE INDEX idx_checkout_orders_artisan_id ON checkout_orders (artisan_id);
CREATE INDEX idx_checkout_orders_piece_id ON checkout_orders (piece_id);
CREATE UNIQUE INDEX idx_checkout_orders_one_paid_per_piece
    ON checkout_orders (piece_id)
    WHERE status = 'PAID';
