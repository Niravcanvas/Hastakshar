# Roadmap

How we get from today's skeleton to a real, working prototype. Anyone can pick up the next unchecked item. Status lives here: tick the box in the same change that finishes the work.

Last updated: 2026-12-10. Deadline: **unknown** (open question), so milestones are ordered by dependency, not by date. Add dates here once the hackathon deadline is known.

## Target: TRL 7

Set by the owner on 2026-12-10: real artisans using a deployed build for real pieces. Claim only the level that can be shown.

| Level | Proof needed | Status on 2026-12-10 |
| --- | --- | --- |
| 4 | Parts work together on a developer machine | In progress: sign-in, profile setup and photo upload verified in the browser against local Postgres, Redis and versitygw |
| 5 | Voice turn, approval, price and listing work with live Gemini | Blocked on keys (**K**) |
| 6 | The same, deployed, on real phones, Hindi and Marathi checked by speakers | Needs hosting (**H**) |
| 7 | 2 to 5 artisans use it for real pieces, with records of what happened | Needs pilot artisans and a real OTP provider (**H**, **K**) |

The orders, inquiries, admin, checkout and SMS code routes are built, and the web app is installable. None of it has run against live Gemini, Razorpay, Twilio, MSG91 or R2, and installing has not been tried on a phone. Known gaps: no refunds, which live payments would need; a spoken number in words ("char din") is not understood during profile setup.

## Ground rules

1. **No dummy data in product paths.** Pages and routes read from the API and the database. When there is nothing yet, they show an honest empty state ("No pieces yet. Press the mic and tell me about one."). Test doubles live only in `tests/`. Fixtures for local development live only in `apps/api/scripts/dev_fixtures.py`, run by `make seed-dev`, refuse to run unless `APP_ENV=development`, and mark every row `is_fixture = true`. The admin console can hide fixtures.
2. **Real or labelled.** A mock is allowed only when the real thing is not obtainable, and then it is labelled in the UI, the API response (`"mock": true`) and the docs (ONDC sandbox, test-mode payments, `DEMO_MODE` OTP).
3. **The invariants in `CONTRIBUTING.md` beat any deadline.** Truth-Lock, approval gate, scoped data, numbers from code, never below the floor.
4. **Contracts first.** HTTP shapes are in `docs/API.md`; agent and service interfaces in `docs/AGENTS_SPEC.md`. Change the contract and its consumers in the same change.
5. **Done means verified.** `make verify` passes, guardrail tests only get stronger, and the demo step it serves works end to end.

## Status key

`[x]` done and verified · `[~]` in progress · `[ ]` not started · **H** needs a human · **K** needs a real key or account

## M0 · Foundation (done)

- [x] Product context, decisions D-01…D-14, survey, market research
- [x] Brand "five threads", Figma file (research, architecture, flows, design system, logo, screens)
- [x] Repo with skeleton: Makefile, compose, CI, Dockerfiles, migration 0001, FastAPI app, Next.js shell
- [x] Domain guardrails: pricing, capacity, approval classifier + hash binding, truth-lock, provenance signing (83 tests)
- [x] Scoped repositories, migration 0002 (forward-only orders, composite FKs, TRUNCATE blocks)
- [x] Screens built from Figma (to be rewired to real data in M1)

## M1 · Real plumbing (no dummy data anywhere)

Goal: a person can sign in, create a piece, upload a photo, and see it back. Nothing hard-coded.

- [x] **Services layer** (`apps/api/app/services/`): `llm` (Gemini), `speech` (Gemini STT/TTS), `storage` (S3 presigned upload and read), `otp` (provider interface + `DEMO_MODE` implementation), each behind a Protocol, each with tests using `httpx.MockTransport` (spec: AGENTS_SPEC §1)
- [x] **Auth and sessions**: phone OTP, Redis sessions with expiry and rate limits, `artisan_id` resolved once per request (API §Auth)
- [x] **Core routes**: `/me`, pieces CRUD, upload URLs, comparables import, health (API §Routes)
- [x] **Migration 0003**: `is_fixture` flags, `comparables` provenance columns (`source_url`, `observed_at`, `imported_by`), `state_wages` config table, `otp_challenges`
- [x] **Web wired to the API**: typed client, auth flow, every screen reads real data with loading, empty and error states; all hard-coded demo content removed
- [x] **Dev fixtures** script (`make seed-dev`, development only, labelled)
- Exit: sign in on a phone, create a piece, upload a photo, reload and see it; `grep -r "Demo data" apps/web/src` returns nothing.

## M2 · The voice turn and the approval gate

Goal: speak, hear a reply, and approve or reject by voice or button, safely.

- [~] **Coordinator**: per-piece state machine (D-02), intent routing, stage permission checks (AGENTS_SPEC §2) (built and tested with test doubles; **K** live Gemini)
- [~] **Turn pipeline** `POST /api/v1/turn`: audio or text in, STT, pending-proposal check first, route, agent, TTS, reply with proposal card, `agent_events` row per step (API §Turn) (built; **K** live speech and Gemini)
- [x] **Approval flow end to end**: create proposal with hash, read aloud, classify, append approval, `can_execute`, execute exactly the stored payload, stage move via `set_stage_from_approved_proposal`
- [~] **PWA recorder**: MediaRecorder chunks ≤ 25 s, offline queue (IndexedDB), reply audio playback, mic and Haan/Na wired to the real turn endpoint (built; not tried on a phone)
- [~] Guardrail integration tests against a real Postgres (`make test-db`, runs in CI with a service container) (tests exist and pass locally; CI has no Postgres, so they are skipped there)
- Exit: say "nahi", change the price, say "haan"; the approvals table shows two rows with the right hashes; no price changed on the first.

## M3 · The agents

The five agents are written and pass their tests with test doubles. None has run against live Gemini, so they stay `[~]`.

- [~] **Darpan** (photos): quality check and retake prompts, attribute extraction into claims with evidence, Truth-Lock gate
- [~] **Kahani** (story): native-language story plus normalized English, craft terms preserved
- [~] **Mol** (price): cost inputs by voice, floor from code, market band from real comparables, suggestion proposal
- [~] **Bazaar** (listing): publish proposal, listing record, ONDC catalog payload (sandbox)
- [~] **Pehchaan** (provenance): sign on publish, QR payload and scannable code on the story card, public verify endpoint and key id
- [ ] **Comparables**: importer (CSV with source and date per row) and admin upload page; **H** collect real comparable listings for ikat, jamdani, kantha and bandhani
- [ ] **Onboarding** by voice: language, name, village, craft, looms, wage assumption
- Exit: D-11 steps 1 and 2 work with real speech in Hindi and Marathi.

## M4 · Commerce

- [~] Storefront reads published pieces only; product page, story page with live signature verification (built; live signature check not tried on a deployed build)
- [~] Checkout in Razorpay **test mode**, webhook with signature check in FastAPI, order created PENDING (tested against Postgres with a stand-in for Razorpay; needs test keys)
- [x] Orders move forward only (Accept, Dispatch, Deliver) behind an approved `order_accept` proposal
- [~] **Saudā**: bulk inquiry form, capacity audit, counter-offer proposal, approval, send (form, capacity and floor audit built; counter-offer and sending not built)
- [x] ONDC mock BPP (`search/select/init/confirm`) labelled sandbox, off unless `ONDC_SANDBOX_ENABLED=true` (see ONDC.md)
- Exit: D-11 step 3 works.

## M5 · Channels and the judge console

- [~] WhatsApp Cloud API webhook into the same turn pipeline, plus an in-app simulator (**K** real number optional) (webhook built and tested with a stand-in for Meta; **K** live number; no in-app simulator)
- [~] Admin console computed from the database: approvals log, zero-violation counters, agent trace and latency, impact metrics, hide-fixtures toggle (pages and routes built; figures not checked against real use)
- [~] Notifications for new inquiries and orders (WhatsApp or in-app) (paid orders show in the app; nothing for inquiries)

## M6 · Hardening and the demo

- [ ] Security audit pass (`security-audit` skill): authz on every route, upload validation, rate limits, CSP without `unsafe-eval` in production
- [ ] Latency work against the 3 s turn budget; retries and fallbacks for free-tier limits
- [ ] Marathi and Hindi QA with a real speaker (**H**); classifier lexicon reviewed by native speakers
- [ ] Deploy (**H** hosting choice, **K** domain), HTTPS, backups
- [ ] `docs/DEMO.md` script and a rehearsed run; deck re-skinned to the new brand
- [ ] Docs match the code (ARCHITECTURE, AGENTS_SPEC, API)

## Dependencies

```text
M0 → M1 → M2 → M3 → M4 → M5 → M6
          └──────→ M3 needs comparables data (human work, start early)
M1 services ──→ M2 coordinator (interfaces fixed in AGENTS_SPEC, so they can be built in parallel)
```

## Parallel work waves

Wave 2 (M3): one job per agent, plus the comparables importer.
Wave 3 (M4–M5): commerce, channels, admin.

## How to pick up work

1. Read `CONTRIBUTING.md`, this file, then the contract the work touches.
2. Take the first unchecked item whose dependencies are done. Say so in the PR or in this file.
3. Write or update tests first for anything under `domain/`, `db/repos/` or the approval path.
4. Run `make verify` (and `make test-db` once it exists). Quote real pass counts.
5. Tick the box, update the doc that describes what you changed.

## Open questions that block or shape work

| Question | Blocks | Default if unanswered |
| --- | --- | --- |
| Hackathon deadline and demo format | all dates | build in order; M6 last |
| SMS or WhatsApp provider for real OTP | real sign-in | `DEMO_MODE` fixed OTP, labelled |
| Source of real market comparables | Mol band quality | floor only, band unavailable |
| Real Marathi speaker | M6 QA | developer-checked only |
| Hosting target (Render, Fly, a VPS, R2) | M6 deploy | local Docker Compose |
| Razorpay test keys, a Gemini API key on a billed project | M2–M4 verification against live APIs | code complete, live calls unverified |
