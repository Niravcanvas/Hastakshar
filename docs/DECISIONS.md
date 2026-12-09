# Decisions

Each decision has a status: **Proposed** (recommended, waiting for the team), **Accepted**, or **Rejected**. Change status here, not in chat. Evidence: `SURVEY.md`, `../research/MARKET.md`.

## D-01 · Position: the artisan's agent, not another marketplace — Proposed

Hastakshar does the digital work *for* the artisan and publishes out to the public rails (ONDC/DigiHaat, India Handmade, WhatsApp catalog, boutique buyers). Our own buyer storefront stays, but as the demo buyer view and the home of the provenance story page.

**Why:** DigiHaat is building an AI cataloguing toolkit and India Handmade charges zero commission; competing as a marketplace loses. "Voice → listing" is table stakes (several hackathon clones). What nobody shows is the artisan staying in charge: approval gate, defended price floor, bulk-deal protection, honest listing, signed provenance. Those five are the pitch.

## D-02 · Orchestration: deterministic state machine in Python, LLM at the edges — Proposed

Keep the custom orchestrator (no LangGraph, no Lyzr). The coordinator is an explicit state machine per **piece**; the LLM is used for (a) intent routing, (b) extracting fields from speech, (c) wording replies in the artisan's language. All numbers, checks and state changes are plain Python with tests.

**Why:** measured 0.5 s/turn on Groq vs 18–40 s on Lyzr; a state machine is easier to prove safe to judges than a prompt.

## D-03 · Approval gate: per-proposal, hash-bound, negation-first — Proposed

- New `proposals` table: `kind` (`price` · `publish` · `counter_offer` · `order_accept` · `deadline`), exact `payload` (JSON), `payload_hash`, the `spoken_summary` the artisan heard, `status` (`pending` → `approved` | `rejected` | `expired`).
- `approvals` is append-only (no UPDATE/DELETE grant), each row references a proposal and its hash, records the utterance/audio, channel (voice / button) and who held the phone if known.
- Executing an action requires an `approved` proposal whose hash matches the payload being executed. Changing anything (price by ₹1) creates a new proposal.
- One pending proposal per artisan at a time, so "haan" always has one meaning.
- Classifier: **negation first** (na, nahi, nako, illa, vendam, na re, cancel…), then an explicit affirmation list per language (haan, ha ji, theek hai, sari, aamaa, hō…), else **unclear → ask again**. Never treat `ok`/`ji` alone as yes. Big Haan / Na buttons as fallback; the button press is also logged.

**Why:** fixes defects 1–2 in `SURVEY.md`. This is the core of the brief.

## D-04 · Mol: cost floor in code, LLM only explains — Proposed

`cost_floor = materials + dyeing/finishing + loom_hours × fair_hourly_wage + overheads` computed in Python. Wage default from a per-state config (skilled minimum wage, stated aloud as an assumption). Market band = min/median/P90 of comparables filtered by craft + material (+ size). `suggested = clamp(median, floor × 1.25, P90)` and **never below floor**; if the band sits below the floor, say so honestly instead of pricing down.

## D-05 · Saudā: capacity and floor checks in code — Proposed

`capacity = days_per_piece × looms × free_days_in_window − committed`; minimum acceptable unit price = `floor × 1.15`. The agent drafts a counter-offer from those numbers and raises a `counter_offer` proposal. Optional: "connect partner weavers in the cluster" as a second option.

## D-06 · Truth-Lock as a real check — Proposed

Darpan outputs a list of claims, each with its evidence (`photo:<id>`, `transcript:<span>`, `measurement`). Claims without evidence are blocked and become a question to the artisan. `truth_lock_passed` is computed (all published claims have evidence), never set to true by default. Images: only exposure/white-balance/background clean-up; the pixels of the piece are never generated.

## D-07 · Pehchaan: signed provenance — Proposed

A canonical JSON record per piece (artisan, cluster, piece id, key attributes, photo hashes, approval ids, created_at) signed with an Ed25519 server key. The QR carries the story URL plus a short signature; the story page verifies and shows "Verified by Hastakshar" or "Not verified". Leaves room for Kosha-style loom evidence later.

## D-08 · Speech and agents on Google Gemini — Accepted (owner, 2026-12-10)

Replaces Sarvam and Groq. Agents: `gemini-4-hydrogen`. STT: `gemini-3.5-transcribe` in verbatim mode; Tamil is not in its language list, so Tamil goes to `gemini-4-hydrogen` as audio input. TTS: `gemini-3.8-flash-tts`. One provider means no speech fallback: when it is down the screen asks the artisan to type. Gemini returns no transcript confidence, so only empty transcripts are rejected before the classifier. Real people's voices need a project with billing on: free-tier content may be used by Google and read by reviewers. Demo languages: **Hindi + one non-Hindi**; pick the second from whoever we can get a real speaker for.

## D-09 · One stack, written down once — Proposed

| Layer | Choice |
| --- | --- |
| Web | Next.js 16 + React 19 + Tailwind v4 (from the owner's Ecom-Face/Ecom-Admin boilerplates, D-13), PWA; one app with artisan, buyer, story and admin routes |
| API | Python FastAPI, modular (`routes/`, `agents/`, `domain/`, `db/`), pydantic models, pytest |
| DB | PostgreSQL 16 + pgvector, SQL migrations (plain `.sql`, numbered) |
| Cache / jobs | Redis (sessions, rate limits, a small job queue for speech) |
| Media | S3 API: versitygw locally (MinIO images stopped being downloadable, 2026-12-10), Cloudflare R2 if deployed |
| AI | Google Gemini for agents and speech (D-08) |
| Channels | PWA first; WhatsApp Cloud API webhook (real if time, simulator otherwise); ONDC Beckn payloads + mock BPP |

Removed from all docs and from the deck: LangGraph, Drizzle, Go gateway, Rust fast paths, Bhashini-as-current (mention as future), Polaris.

## D-10 · One brand — Superseded by D-14

Superseded; see D-14.

## D-11 · Demo scope (what must work live) — Proposed

1. New artisan onboards by voice in a non-Hindi language.
2. One piece: speak + photos → Darpan retake prompt → story + listing + price → read aloud → artisan says **"nahi"**, changes price → says **"haan"** → published → QR story card with verified signature.
3. Buyer sends a bulk inquiry beyond capacity → Saudā counter-offer → artisan approves → counter-offer sent.
4. Approvals log shown: every commitment has a haan with the exact terms.
Everything else is secondary.

## D-12 · Clean repo with no history — Proposed

New repository, single initial commit, restructured as `apps/web`, `apps/api`, `docs/`, `infra/`. Old repo archived read-only.

## D-13 · Web baseline from the owner's Ecom boilerplates — Proposed


**Why:** newer stack (Next 16 / React 19 / Tailwind v4) than the prototype's Next 14 + HeroUI, already hardened (CSP, rate limits, webhook signature checks), and it adds real test-mode UPI payment to the demo.

---

## D-14 · Brand: five threads on white — Accepted (owner, 2026-12-09)

White canvas, warm greys, ink text; five thread colours (indigo, lac, rose, turmeric, neem) used only for identity (mark, tags, charts); green and red reserved for Haan and Na. Google Sans Flex for Latin (Inter fallback), Noto Sans for Indic scripts. Icons: Lucide, 1.75 stroke, always with a word. Working docs and Figma working pages (research, architecture, flows, components) are monochrome Inter. Spec: `docs/BRAND.md`; Figma Brand page.

**Why:** the owner wants a minimal, premium, engineering-friendly look. Research (Google, Figma, Radix colour scale, OKLCH) shows that look comes from neutral dominance with one job per colour. Revisit only if judges or users find the product too plain.

## Open questions for the team

1. Hackathon name, **submission deadline**, judging criteria, demo format (live or video)?
2. Where should the new repo live — keep `joyboy-pega/Hastakshar` (re-initialised), or a new org/repo name? Who should be admin?
3. Second demo language, and do we have a real speaker (ideally an artisan) for it?
4. Budget for the billed Gemini project during judging and the pilot?
5. Pilot partner name for slide 13 (currently "[name]", "[30] artisans")?
6. Do we register as a real ONDC seller app, or present ONDC as payloads + mock (honest framing)?

## Owner answers, 2026-12-09

- Second demo language: **Marathi** (after Hindi).
- ONDC: **labelled sandbox** (mock BPP), no real registration.
- Gemini: design for rate limits (retries; cached demo replies must be labelled). Use a billed project before any real artisan's voice is sent (D-08).
- Hackathon name, deadline, demo speaker: **still open**.
- Repo host and pilot partner: **still open** (owner will create the GitHub repo and add the remote).
