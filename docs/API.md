# API contract (v1)

Source of truth for the HTTP surface between `apps/web` and `apps/api`. Change this file and both sides in the same change. Base path `/api/v1`. JSON UTF-8. Money is a decimal **string** in rupees (`"2600"`), never a float. Times are ISO 8601 UTC. IDs are UUID strings.

## Conventions

- **Auth.** `Authorization: Bearer <session_token>`. Public routes are marked *public*. Every other route resolves `artisan_id` from the session exactly once, in a dependency `current_artisan`, and passes it down. Routes never accept `artisan_id` from the client.
- **Errors.** `{"error": {"code": "<snake_case>", "message": "<for developers>", "details": {...}?}}` with the right HTTP status. Codes used: `unauthenticated` 401, `forbidden` 403, `not_found` 404, `validation_error` 422, `rate_limited` 429 (with `Retry-After`), `conflict` 409, `proposal_pending` 409, `upstream_unavailable` 503.
- **Mocks.** Any mocked integration includes `"mock": true` in its response.
- **Pagination.** `?limit=` (default 50, max 100) and `?cursor=`; responses `{"items": [...], "next_cursor": "..."|null}`.
- **Idempotency.** `POST` routes that create orders, proposals or uploads accept `Idempotency-Key`; the same key returns the first result.
- **Languages.** BCP-47 codes: `hi-IN`, `mr-IN`, `ta-IN`, `bn-IN`, `te-IN`, `gu-IN`, `en-IN`.

## Auth (public)

| Method | Path | Body | Response |
| --- | --- | --- | --- |
| POST | `/auth/otp/request` | `{phone}` (E.164) | `202 {challenge_id, expires_in, mock}`; `mock: true` when `DEMO_MODE` is on (then the code is fixed and the client must say so) |
| POST | `/auth/otp/verify` | `{challenge_id, code}` | `{session_token, expires_at, artisan: Artisan, is_new}` |
| POST | `/auth/logout` | none | `204` |

Rate limits: 3 OTP requests per phone per 10 min, 5 verify attempts per challenge.

## Artisan

`GET /me` → `Artisan`; `PATCH /me` with any of `{name_native, name_en, locale, village, cluster, cluster_native, craft, looms, days_per_piece_default, wage_rate_inr_hr}`.

```json
Artisan = {"id","phone_masked","name_native","name_en","locale","village","cluster","cluster_native","craft","looms","days_per_piece_default","wage_rate_inr_hr","onboarded": bool}
```

`onboarded` is computed: locale, name, craft, looms all set.

## Pieces

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/pieces?stage=` | the artisan's pieces, newest first |
| POST | `/pieces` | `{title?}` → `201 Piece` stage `DRAFT` |
| GET | `/pieces/{id}` | `404` if not the artisan's |
| PATCH | `/pieces/{id}` | allowlisted fields only (title, attributes, story_*, craft_terms, cost_inputs) ; never `stage`, `price_inr`, `truth_lock_passed` |
| POST | `/pieces/{id}/photos/upload-url` | `{content_type, sha256, bytes}` → `{upload_url, photo_key, expires_in}` (PUT directly to storage; content types jpeg/png/webp; max 8 MiB) |
| POST | `/pieces/{id}/photos` | `{photo_key, sha256}` after upload → `Piece` (server verifies the object exists and the hash) |
| GET | `/pieces/{id}/photos/{photo_key}/url` | short-lived signed GET |

```json
Piece = {"id","stage","title","attributes","claims":[{"attribute","value","evidence":["photo:<key>"|"transcript:<id>"|"measurement:<ref>"]}],"truth_lock_passed","photos":[{"key","sha256"}],"story_native","story_en","craft_terms","cost_floor_inr","market_band":{"min","median","p90","n"}|null,"price_inr","created_at","updated_at"}
```

`stage`, `price_inr`, `cost_floor_inr`, `market_band`, `truth_lock_passed` are read-only to clients; only the coordinator and approved proposals change them.

## Turn (the voice and text loop)

`POST /turn` — `multipart/form-data` (audio) or JSON (text). Fields: `piece_id?`, `lang?` (hint), `audio` (webm/ogg/wav/mp4, ≤ 25 s, ≤ 2 MiB) **or** `text`, `channel` (`pwa`|`button`).

Button taps use JSON: `{"channel":"button","proposal_id","decision":"HAAN"|"NA"}`; the server still checks the hash and status.

Response:

```json
{
  "turn_id": "uuid",
  "transcript": {"text_native","lang","confidence"} | null,
  "reply": {"text_native","text_en","audio_url": "signed url"|null,"lang"},
  "proposal": null | {"id","kind","spoken_summary","payload","payload_hash","status":"pending","expires_at"},
  "piece": Piece | null,
  "needs": null | "repeat" | "photo_retake" | "type_instead",
  "degraded": ["tts_fallback","stt_fallback"]
}
```

Behaviour that clients may rely on: if a proposal is pending, the next utterance is classified first (HAAN, NA, UNCLEAR); UNCLEAR re-reads the proposal; one pending proposal per artisan (`proposal_pending` 409 only on a second explicit create). A proposal expires after 24 h.

`GET /proposals/pending` → the pending proposal or `404`. `GET /proposals/{id}` → proposal with its approvals (read-only).

## Market and comparables

`GET /market/band?craft=&material=&size=` → `{band: {...}|null, n, sources: [{source, observed_at}]}` (`band: null` with `n: 0` when there is no data; the client says so).
`POST /admin/comparables/import` (admin) — CSV upload (`craft, material, size, price_inr, source, source_url, observed_at`), validated row by row; returns `{imported, rejected: [{row, reason}]}`.

## Inquiries and orders (M4)

`POST /public/inquiries` (public, rate limited) `{piece_id, buyer_name, buyer_contact, qty, offered_unit_price_inr, requested_days}` → `201`. `GET /inquiries`, `GET /inquiries/{id}` (artisan). Counter-offers are proposals, never direct writes.
`POST /public/checkout` (public) creates a Razorpay **test-mode** order `{piece_id, buyer_name, buyer_contact}` → `{razorpay_order_id, amount_inr, mock: false, test_mode: true}`. `POST /webhooks/razorpay` verifies the signature. `GET /orders`, `POST /orders/{id}/advance` `{to}` (requires an approved `order_accept` proposal for acceptance; later steps forward-only).

## Public

`GET /public/pieces?craft=&cluster=&q=&cursor=` — published pieces only, with maker and cluster. `GET /public/pieces/{id}`. `GET /public/story/{id}` → `{piece, maker, provenance: {record, signature, key_id, verified: bool}}`. `GET /public/provenance/key` → `{key_id, public_key}`.

## Admin (admin role)

`GET /admin/overview` → counts computed from the database: `{proposals_total, proposals_approved_before_execution, executions_without_matching_haan, below_floor_blocked, median_reply_ms, fixtures_hidden}`. `GET /admin/approvals?limit=` , `GET /admin/agent-trace?turn_id=`, `GET /admin/artisans`. Admin role comes from `ADMIN_PHONES` allowlist in env.

## Health

`GET /healthz` (no prefix) → `{"status":"ok"}`. `GET /readyz` → checks db, redis, storage; `503` if any fails.
