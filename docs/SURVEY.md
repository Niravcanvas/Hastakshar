# Survey of the existing work (2026-12-09)


## 1. Inventory

| Area | What is there | State |
| --- | --- | --- |
| Pitch deck (`Hastakshar.pdf`, 15 slides) | Problem, users, six agents, journey, guardrails, Mol pricing, stack, field questions, impact | **Strongest asset.** Clear story, sourced stats, a real visual identity. |
| `docs/` (root) | ARCHITECTURE, AGENT_SPECIFICATIONS, DESIGN, TECH_STACK | Aspirational; describes a stack that was never built (see §3). |
| `rnd/docs/` | Voice R&D report, Groq vs Lyzr benchmark, build plans, language matrix, Lyzr guide | Useful evidence (latency numbers), mixed with superseded plans. |
| `rnd/voice/` | Faster-Whisper + Piper offline pipeline, benchmarks | Works for Hindi; weak for other Indic languages (Whisper base, Piper has few Indic voices). |
| `rnd/backend/` | FastAPI, 33 routes in one 676-line `main.py`, 588-line `db.py` (psycopg, raw SQL), custom orchestrator + 5 agent classes, Groq client | **Real, running prototype.** Core of what we keep. |
| `rnd/frontend/` | Next.js 14, HeroUI, 11 routes: storefront `/`, `/studio`, `/onboarding`, `/login`, `/products`, `/orders`, `/profile`, `/story/[id]`, `/admin`, `/marketplace` | Works; styled as Shopify Polaris monochrome, which does not match the brand. |
| `rnd/db/init.sql` | 10 tables incl. approvals, bulk_inquiries, orders, artisan_memories, agent_events | Good base; needs per-proposal approvals and constraints. |
| `rnd/compose.yaml` | db (pgvector), redis, minio, voice, backend, frontend with RAM caps | Good. |
| Figma `HS-Dev` | Empty | To build. |

## 2. What holds up (keep)

- **The product idea and the two-rule framing.** Directly answers the brief.
- **Custom, deterministic orchestrator** instead of LangGraph/Lyzr. Measured: Groq ~0.5 s vs Lyzr 18–40 s per turn (`rnd/docs/GROQ_VS_LYZR_BENCHMARK.md`). Keep it, make it a proper state machine.
- **Groq for LLM** (fast enough for a voice loop) and the **`STT_MODE` / `TTS_MODE` switches** for 8 GB vs 16 GB laptops.
- **Bilingual storage** (native transcript + normalized English + preserved craft terms).
- **Order transitions forward-only, no delete.**
- **Docker Compose stack with memory limits.**
- **Agent names, voice-first UX ideas** (tap-to-hear language cards, "Saved locally · will sync" pill, 56 px mic and Haan/Na buttons).

## 3. Contradictions between docs and code (must be settled once)

| Topic | Root docs / deck say | Code / R&D says |
| --- | --- | --- |
| Orchestration | LangGraph StateGraph with interrupt | Custom pure-Python orchestrator, "zero LangGraph" |
| LLM | Gemini or OpenAI | Groq `qwen/qwen3.8-27b` only |
| Speech | Bhashini / AI4Bharat IndicConformer + IndicTTS | Groq Whisper or local Faster-Whisper + Piper / browser TTS |
| ORM / DB | PostgreSQL + Drizzle | PostgreSQL + psycopg raw SQL (Python, so Drizzle cannot apply) |
| Services | Node gateway + Go webhook + Rust fast paths | One FastAPI service |
| Storage | Cloudflare R2 | MinIO / SeaweedFS (S3 API) locally |
| UI | Deck: navy/terracotta/marigold handcrafted identity | App: Shopify Polaris monochrome, `#008060` emerald |
| Auth | Phone OTP + Argon2id + Turnstile | Fixed OTP `1234`, admin `admin123` in config defaults |

The deck's "Rust fast paths / Go gateway" is the most exposed claim in front of judges: none of it exists. Proposed resolution in `DECISIONS.md`.

## 4. Defects that break the brief's hard rules

These are the ones a judge can hit in a live demo. File references are to the old repo (`rnd/backend/app/`).

1. **"No" can be heard as "yes".** `agents/orchestrator.py:25-26` checks the HAAN regex before the NA regex, and HAAN includes `ji`, `ha`, `ok`. *"Nahi ji"* (no thanks) matches `ji` → approved → published. Also `ha` matches inside ordinary replies.
2. **Approval is not tied to a proposal.** The gate is a single `products.status = 'awaiting_approval'` flag (`orchestrator.py:55`). Saudā sets the *product* to awaiting approval (`agents/specialists.py:85`), so a haan to a bulk counter-offer **publishes the product** instead of sending the counter-offer. The approvals log stores a text summary, not the exact price/qty/deadline the artisan heard.
3. **Truth-Lock is always "passed".** `specialists.py:40` sets `truth_lock_verified = True` unconditionally, even when claims were blocked. No check against photos.
4. **The LLM does the cost-floor arithmetic.** `MolAgent` (`specialists.py:51-74`) asks the model for `cost_floor_inr` and trusts it. A wrong sum silently becomes the floor that protects the artisan. Market comparables are `LIMIT 5` regardless of craft or material.
5. **Saudā has no capacity data.** The prompt says "audit capacity" but the agent receives none; the capacity math lives only in the inquiry route.
6. **Provenance is not tamper-evident.** `services/qr_card.py` encodes a plain URL; nothing is signed, though docs and deck say "tamper-evident".
7. **One product per chat session** (`db.py:209`). An artisan cannot work on two pieces, or come back to a draft from another session.
8. **Weak auth defaults.** Fixed OTP and admin password in `config.py`; tokens in Redis with no rate limit. Fine for a demo only if clearly labelled demo mode.

## 5. Structural problems

- `main.py` holds every route; `db.py` holds every query. No tests anywhere.
- Everything lives under `rnd/` while the root has workspace files pointing at it, so "what is the product" is unclear.
- Docs describe four different architectures across eight files.
- Git author is a single handle for all 84 commits; history mixes experiments and polish commits. No secrets were found in history (only a truncated Groq key prefix in a doc); a clean-history repo is a tidiness choice, not a security necessity.

## 6. What the survey implies

1. Keep the backend core and voice switches; restructure into modules with tests.
2. Replace the gate with a **per-proposal approval** model and a strict, tested haan/na classifier with a button fallback.
3. Move Mol's math and Saudā's capacity check into **pure Python functions**; the LLM only explains the numbers.
4. Make Truth-Lock a real check (claims ↔ evidence) and Pehchaan a **signed** record.
5. One architecture document, one brand, matching the deck.
6. Rebuild the UI on the deck's identity, designed in Figma first.

Details and choices: `DECISIONS.md`.
