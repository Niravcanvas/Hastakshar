# Architecture (target)

Status: **draft for team review**, follows the Proposed decisions D-02 to D-09 in `DECISIONS.md`. Once accepted, this is the only architecture document, and it describes the code as built.

## 1. System at a glance

```text
 Artisan (voice + photos)                   Buyer
   │ PWA  │ WhatsApp                          │ storefront │ QR scan │ ONDC buyer apps
   ▼      ▼                                   ▼            ▼         ▼
┌──────────────────────────── apps/web (Next.js) ────────────────────────────┐
│ artisan: talk · pieces · sales · profile   buyer: shop · inquiry   story/[id]│
└───────────────┬──────────────────────────────────────────────┬──────────────┘
                │ REST + typed client                          │
┌───────────────▼──────────────── apps/api (FastAPI) ──────────▼──────────────┐
│ routes ─► Coordinator (state machine per piece)                             │
│             ├─ Kahani  ├─ Darpan  ├─ Mol  ├─ Saudā  ├─ Bazaar  ├─ Pehchaan  │
│             ▼                                                               │
│          domain/ (pure, tested): pricing · capacity · approval · truth_lock │
│                                  · provenance (Ed25519)                     │
│          db/ scoped repositories (artisan_id on every call)                 │
│          services/: llm (Groq) · speech (Sarvam → fallbacks) · storage (S3) │
│                     · whatsapp · ondc (Beckn payloads / mock BPP)           │
└──────┬──────────────┬──────────────┬───────────────────────────────────────┘
       ▼              ▼              ▼
   PostgreSQL 16    Redis         S3 (versitygw / R2)
   + pgvector       sessions,     photos, voice notes,
                    rate limits,  QR images
                    speech jobs
```

## 2. One turn

1. Audio (or text) arrives with `artisan_id` (session token) and, if any, `piece_id`.
2. **Speech**: STT → `{text_native, lang, confidence}`; low confidence → ask to repeat.
3. **Pending proposal?** If the artisan has one, the **approval classifier** runs first (negation → affirmation → unclear). Approved → execute exactly that payload (hash check) → log. Rejected → log, ask what to change. Unclear → re-read the proposal.
4. Otherwise the **router** (LLM, temperature 0, JSON) picks an intent; the coordinator checks it is allowed in the piece's current stage.
5. The **agent** extracts inputs with the LLM, calls domain functions for any numbers or checks, writes through scoped repos, and may raise **one** proposal.
6. **Reply**: the agent's text in the artisan's language → TTS → audio + text + the proposal card (if any) back to the client.
7. Every step is written to `agent_events` (agent, latency, tokens) for the admin console.

## 3. Piece lifecycle

```text
DRAFT ─► PHOTOS_OK ─► STORY_OK ─► LISTING_OK ─► PRICED ─(price proposal haan)─► APPROVED
                                                  ▲                               │
                                                  └──────────(na: edit)───────────┤
                                                                     (publish proposal haan)
                                                                                  ▼
                                                                   PUBLISHED ─► SOLD
```

Stages can be revisited (the artisan may talk about the story after pricing); `APPROVED` and `PUBLISHED` are only reachable through an approved proposal.

## 4. Data model (core tables)

| Table | Key columns | Rules |
| --- | --- | --- |
| `artisans` | id, phone, name_native, name_en, locale, village, cluster, craft, looms, days_per_piece_default, wage_rate_inr_hr | |
| `pieces` | id, artisan_id, stage, title, attributes (jsonb), claims (jsonb: claim, evidence), truth_lock_passed, photos (jsonb), story_native, story_en, craft_terms[], cost_inputs (jsonb), cost_floor_inr, market_band (jsonb), price_inr | `artisan_id` NOT NULL |
| `proposals` | id, artisan_id, piece_id, inquiry_id?, kind, payload (jsonb), payload_hash, spoken_summary, status, created_at, decided_at | one `pending` per artisan (partial unique index) |
| `approvals` | id, proposal_id, payload_hash, decision, utterance_native, audio_key, channel, created_at | append-only (no UPDATE/DELETE grant) |
| `inquiries` | id, piece_id, artisan_id, buyer, qty, offered_price_inr, requested_days, capacity_audit (jsonb), counter_offer (jsonb), status | |
| `orders` | id, piece_id, artisan_id, buyer, amount_inr, channel, status | forward-only transitions |
| `provenance` | piece_id, record (jsonb), signature, key_id, created_at | immutable |
| `comparables` | id, craft, material, size, price_inr, source, embedding vector | |
| `sessions`, `messages`, `artisan_memories`, `agent_events`, `qr_scans` | as in prototype | |

## 5. Domain functions (pure, tested)

| Module | Functions |
| --- | --- |
| `pricing` | `cost_floor(inputs, wage_rate) -> Floor`, `market_band(comparables) -> Band`, `suggest_price(floor, band) -> Suggestion` |
| `capacity` | `free_capacity(artisan, commitments, window_days) -> int`, `counter_offer(inquiry, floor, capacity) -> Offer` |
| `approval` | `classify(utterance, lang) -> HAAN / NA / UNCLEAR`, `payload_hash(payload) -> str`, `can_execute(proposal, payload) -> bool` |
| `truth_lock` | `check(claims, evidence) -> (passed, blocked_claims)` |
| `provenance` | `canonical_record(piece) -> dict`, `sign(record) -> sig`, `verify(record, sig) -> bool` |

## 6. Channels

- **PWA** (primary for the demo): MediaRecorder → upload; offline queue in IndexedDB; audio playback of replies.
- **WhatsApp**: Cloud API webhook → same turn pipeline; replies as voice notes + interactive Haan/Na buttons. Simulator route for demos without a verified number.
- **ONDC**: Bazaar builds Beckn `on_search` catalog items; a mock BPP endpoint answers `search/select/init/confirm` for the demo. Labelled as sandbox unless we register.

## 7. Security

Phone OTP (demo mode: fixed OTP, clearly flagged, disabled outside `DEMO_MODE`), session tokens in Redis with expiry and rate limits, scoped repos, signed media URLs, append-only approvals, Ed25519 provenance key from env, no secrets in git.

## 8. Agent boundaries

| Agent | Reads | Calls (domain) | Writes | May propose |
| --- | --- | --- | --- | --- |
| Coordinator | session, piece stage | none | `agent_events`; stage moves only through approval | none |
| Darpan (photos) | photos, piece | `truth_lock.check` | photos, claims + evidence | none |
| Kahani (story) | claims, artisan words | `truth_lock.check` | story native + en, craft terms | none |
| Mol (price) | cost inputs, comparables | `pricing.*` | cost floor, market band | price |
| Bazaar (listing) | piece, approved price | none | listing, ONDC catalog item | publish |
| Saudā (bulk) | inquiry, capacity | `capacity.*` | capacity audit, counter-offer draft | counter-offer, deadline |
| Pehchaan (provenance) | piece, evidence | `provenance.*` | provenance record (immutable) | none |

## 9. Latency budget (target 3 s, end of speech to start of audio)

STT ≤ 800 ms · classifier/router ≤ 250 ms · LLM extract ≤ 900 ms · domain + DB ≤ 100 ms · TTS ≤ 700 ms · network + render ≤ 250 ms. Each step has a fallback (see 10); none may guess a number.

## 10. Failure paths (fail closed)

Low STT confidence: ask to repeat. Unclear haan/na: re-read the proposal. Hash mismatch: reject and create a new proposal. Invalid LLM JSON: retry once, then ask a simpler question. Provider outage: switch to the fallback and flag it in `agent_events`. No comparables: show the floor only; never invent a band.

## 11. Approval sequence

Agent builds the payload and `payload_hash` → API stores one pending proposal → client shows the card and reads the same summary aloud → artisan says or taps haan/na → `approval.classify` → API appends to `approvals` → `can_execute` recomputes the hash and compares before the single write → `agent_events` records the chain.

## 12. Local stack

`web` :3000 → `api` :8000 → `db` (pgvector/pg16) :5432, `redis` :6379, `storage` (versitygw) :9000 (bucket init by `storage-init`). `make up`, `make migrate`, `make seed`, `make verify`.
