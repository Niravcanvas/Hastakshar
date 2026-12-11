-- Hastakshar M6 hardening: order decline + Razorpay refund tracking

ALTER TABLE orders
    DROP CONSTRAINT IF EXISTS orders_status_check;

ALTER TABLE orders
    ADD CONSTRAINT orders_status_check
    CHECK (status IN ('PENDING', 'ACCEPTED', 'DISPATCHED', 'DELIVERED', 'DECLINED'));

ALTER TABLE orders
    ADD COLUMN IF NOT EXISTS razorpay_refund_id TEXT,
    ADD COLUMN IF NOT EXISTS refunded_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS decline_reason TEXT;

CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_razorpay_refund_id
    ON orders (razorpay_refund_id)
    WHERE razorpay_refund_id IS NOT NULL;

DROP INDEX IF EXISTS idx_orders_one_paid_checkout_per_piece;
CREATE UNIQUE INDEX idx_orders_one_paid_checkout_per_piece
    ON orders (piece_id)
    WHERE razorpay_order_id IS NOT NULL AND status <> 'DECLINED';

ALTER TABLE checkout_orders
    DROP CONSTRAINT IF EXISTS checkout_orders_status_check;

ALTER TABLE checkout_orders
    ADD CONSTRAINT checkout_orders_status_check
    CHECK (status IN ('CREATED', 'PAID', 'FAILED', 'REFUNDED'));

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

    IF OLD.status = 'DECLINED' THEN
        RAISE EXCEPTION 'orders: DECLINED order cannot be updated';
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

    IF OLD.status = 'PENDING' AND NEW.status = 'DECLINED' THEN
        RETURN NEW;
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
