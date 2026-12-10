# ONDC Sandbox (Mock Seller App / BPP)

Hastakshar includes a **labelled ONDC:RET16 sandbox** for local demos and protocol walk-throughs.

> **Sandbox only:** Every response carries `"mock": true`, `"sandbox": true`, and `"network": "ondc-sandbox"`. It is **not** connected to the live ONDC network, performs **no** Beckn Ed25519 header signing or verification, and answers synchronously with `on_search`, `on_select`, `on_init`, and `on_confirm`.

## Enabling and rate limits

- **Feature flag:** `ONDC_SANDBOX_ENABLED=false` by default (see `.env.example`). When `false`, all `/api/v1/ondc/*` endpoints return `404 not_found`.
- **Rate limit:** Public endpoints rate-limited per client IP (`resolve_client_ip` + `check_rate_limit`, 30 requests per 10 minutes per action).

## Endpoints and guardrails

| Method | Path | Response | Behaviour |
| --- | --- | --- | --- |
| `POST` | `/api/v1/ondc/search` | `on_search` | Lists `PUBLISHED` pieces only (hides `is_fixture=true` in `APP_ENV=production`), built with `build_ondc_catalog_item` so Truth-Lock and cost-floor guardrails apply. Never returns phone numbers or private data. |
| `POST` | `/api/v1/ondc/select` | `on_select` | Quotes the stored database `price_inr` for 1 unit. Strict request model rejects any caller-supplied price (`422`). Rejects pieces below `cost_floor_inr` (`409`) and unknown or `SOLD` pieces (`404`). |
| `POST` | `/api/v1/ondc/init` | `on_init` | Returns a sandbox order draft quoted from the stored database `price_inr` for 1 unit, with the same floor and availability checks. |
| `POST` | `/api/v1/ondc/confirm` | `on_confirm` | **Simulation only.** Returns `state: "SANDBOX_CONFIRMED_NO_WRITE"` and a `sandbox_notice`. **Creates no orders, proposals, or approvals and modifies no pieces.** |

## `curl` walk-through

Start the API with `ONDC_SANDBOX_ENABLED=true`:

```bash
BASE_URL="http://localhost:8000/api/v1/ondc"
```

### 1. `search`

```bash
curl -sS -X POST "$BASE_URL/search" \
  -H "Content-Type: application/json" \
  -d '{
    "context": {
      "domain": "ONDC:RET16",
      "action": "search",
      "bap_id": "demo-bap.local",
      "bap_uri": "https://demo-bap.local/beckn",
      "transaction_id": "txn-001",
      "message_id": "msg-001"
    },
    "message": {
      "intent": {
        "category": {"id": "Paithani"}
      }
    }
  }' | jq .
```

Pick an item `id` (`<PIECE_ID>`) from `message.catalog["bpp/providers"][0].items[0].id`.

### 2. `select`

```bash
curl -sS -X POST "$BASE_URL/select" \
  -H "Content-Type: application/json" \
  -d '{
    "context": {
      "domain": "ONDC:RET16",
      "action": "select",
      "bap_id": "demo-bap.local",
      "bap_uri": "https://demo-bap.local/beckn",
      "transaction_id": "txn-001",
      "message_id": "msg-002"
    },
    "message": {
      "order": {
        "items": [{"id": "<PIECE_ID>", "quantity": {"count": 1}}]
      }
    }
  }' | jq .
```

### 3. `init`

```bash
curl -sS -X POST "$BASE_URL/init" \
  -H "Content-Type: application/json" \
  -d '{
    "context": {
      "domain": "ONDC:RET16",
      "action": "init",
      "bap_id": "demo-bap.local",
      "bap_uri": "https://demo-bap.local/beckn",
      "transaction_id": "txn-001",
      "message_id": "msg-003"
    },
    "message": {
      "order": {
        "items": [{"id": "<PIECE_ID>", "quantity": {"count": 1}}],
        "billing": {"name": "Demo Buyer"},
        "fulfillment": {"id": "F1", "type": "Delivery"}
      }
    }
  }' | jq .
```

### 4. `confirm` (no DB writes)

```bash
curl -sS -X POST "$BASE_URL/confirm" \
  -H "Content-Type: application/json" \
  -d '{
    "context": {
      "domain": "ONDC:RET16",
      "action": "confirm",
      "bap_id": "demo-bap.local",
      "bap_uri": "https://demo-bap.local/beckn",
      "transaction_id": "txn-001",
      "message_id": "msg-004"
    },
    "message": {
      "order": {
        "items": [{"id": "<PIECE_ID>", "quantity": {"count": 1}}],
        "billing": {"name": "Demo Buyer"},
        "fulfillment": {"id": "F1", "type": "Delivery"}
      }
    }
  }' | jq .
```

## What real ONDC participation would need

Moving from this sandbox to a live ONDC Seller App (BPP) on `ONDC:RET16` requires:

1. **ONDC Registry onboarding:** Registering a `subscriber_id`, `unique_key_id`, `subscriber_url`, and domain (`ONDC:RET16`) with the ONDC registry, plus completing pre-prod/prod compliance sign-off (`[UNVERIFIED]` — exact portal workflow and current ONDC v1.2.x certification checklist not verified against live ONDC docs here).
2. **Ed25519 request signing and verification:** Signing every outbound `on_*` callback with a BLAKE-512 body digest and Ed25519 `Authorization: Signature ...` header, and verifying incoming BAP `Authorization` headers by looking up the caller's public key in the ONDC `/lookup` registry (`[UNVERIFIED]` — exact header parameters and key-rotation TTL not verified against live ONDC specs here).
3. **Asynchronous Beckn callbacks:** Live ONDC BPPs return a synchronous `ACK`/`NACK` to `search`/`select`/`init`/`confirm` and POST the `on_*` payload asynchronously to the BAP's `bap_uri` (via a background worker/queue), rather than returning `on_*` inline.
4. **Order persistence, Haan gate, and post-fulfillment flows:** A real `confirm` would create a `PENDING` order; as with storefront orders, the maker then asks to accept it, hears the summary, and approves with a spoken `HAAN` before the piece moves to `SOLD`. Live participation also requires Issue & Grievance Management (IGM) and Reconciliation & Settlement Framework (RSF) endpoints (`[UNVERIFIED]` — exact IGM/RSF schema versions not verified here).
