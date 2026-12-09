# Hastakshar — global context

Read this first. It is the single source of truth for *what* we are building and *why*. How we build it lives in `ARCHITECTURE.md`; open choices live in `DECISIONS.md`.

Last updated: 2026-12-09.

## One line

**Hastakshar (हस्ताक्षर, "signature")** is a voice-first team of AI agents that works *for* an artisan: it lists, prices, tells the story of and sells their work, and never commits to anything without the artisan's spoken **"haan"**.

Tagline (from the pitch deck): *The maker's signature, carried all the way to the buyer.*

## The hackathon

- Track: **Problem statement 7.1 · Agentic AI** — "Artisans and weavers depend on middlemen…".
- The brief sets **two hard rules**, which are our non-negotiables:
  1. **Truth-Lock** — listings describe the product exactly as it is.
  2. **Approval gate** — every commitment goes back to the artisan.
- Team **The Legendary Tea Party**:

| Person | Owns |
| --- | --- |
| Nirav Thakur (@Niravcanvas) | Frontend, PWA, UI/UX, design system, Figma |
| Joy Kujur (@joyboy-pega) | Agent graph, speech pipeline, backend orchestration |
| Advait Patil (@ady6615) | Backend APIs, ONDC/Beckn, storage, database |

- Open facts to fill in: hackathon name, submission deadline, judging criteria, demo format (live / video), pilot partner name. See `DECISIONS.md` → Open questions.

## The problem (what the pitch says, with sources in `research/MARKET.md`)

- A handwoven Kanjeevaram sari retails for ₹30,000+; the average craft worker adds ≈ ₹270 of value per day.
- 26.7 lakh handloom weavers + 8.5 lakh allied workers; 71% women, ~90% rural, 1 in 4 without formal schooling.
- Value leaks in four places: **invisible online** (listing needs photography and digital skills), **story erased** (trader strips name and village), **price-blind** (traders set prices; bulk orders negotiated blind), **next generation leaves** (unreliable income).
- New in 2025–26: AI-generated and powerloom copies of GI-tagged crafts (e.g. Patola prints from Surat) make **proof of handmade origin** worth real money (50–100% price gap between genuine and fake).

**Design consequence:** it has to work **by voice, in the artisan's own language, on the household's shared phone**, often with a family member holding it.

## Who uses it

| User | Where | What they need |
| --- | --- | --- |
| **Artisan / weaver** (primary) | WhatsApp voice notes; a light PWA | List a piece by talking and snapping photos; hear the proposed price and story read back; say haan/na; hear when something sells. |
| **Family co-pilot** | Same phone | Help with photos and typing — but the artisan's own voice approves. |
| **Buyer** (retail or boutique) | Story page via QR, storefront / ONDC buyer apps | Trust that it is handmade and by whom; buy; send a bulk inquiry. |
| **Cooperative / cluster lead** (later) | Dashboard | See members' pieces, capacity, orders. |
| **Judges** (this month) | Live demo | See agents cooperate, guardrails hold, and the artisan stay in charge. |

## What Hastakshar is (and is not)

**Is:** the artisan's *agent*. A layer that sits between the artisan and existing sales rails (ONDC / DigiHaat, India Handmade, WhatsApp catalog, boutique buyers) and does the digital work for them, under their control.

**Is not:** another marketplace competing for buyers. Our own buyer storefront exists to demo the end-to-end flow and to host the provenance story page; the real distribution goes out to the public rails. (Proposed in `DECISIONS.md` D-01.)

## The agent team

A **Coordinator** routes each turn; six specialists do the work. Names are Hindi words and part of the brand.

| Agent | Meaning | Job | Commits anything? |
| --- | --- | --- | --- |
| **Kahani** | story | Voice interview, one question at a time; writes the artisan's story in their own words (native + English). | No |
| **Darpan** | mirror | Coaches phone photos; extracts attributes; enforces Truth-Lock. | No |
| **Mol** | price | Deterministic cost floor + market band → suggested price, read aloud. | Proposes a price → gate |
| **Bazaar** | market | Publishes approved listings to storefront / ONDC / WhatsApp; routes orders. | Only after haan |
| **Saudā** | deal | Screens bulk inquiries against loom capacity and cost floor; drafts counter-offers. | Proposes a deal → gate |
| **Pehchaan** | identity | Signed provenance record + QR story card per piece. | No |

## The three guardrails (non-negotiable, enforced in code, tested)

1. **Truth-Lock.** Every listed attribute traces to a photo, a measurement or the artisan's own words. No generative edits to the product image (light and background clean-up only). Unverified claims are blocked and asked about, never published.
2. **Approval gate.** Price, quantity, discount, deadline, publish and counter-offer each need an explicit **haan** from the artisan, tied to that exact proposal. Agents draft; they never accept. Every decision is written to an append-only approvals log.
3. **Scoped data access.** Agents never get raw SQL or blanket CRUD. Every tool takes `artisan_id` and is scoped to it. Orders move forward only (`PENDING → ACCEPTED → DISPATCHED → DELIVERED`); approvals and completed sales are never deleted.

**Success metrics that must stay at zero:** listings that misdescribe the product · commitments made without approval · quotes below the artisan's cost floor.

**Success metrics we grow:** share of final price reaching the artisan · paid working days per month · time to list a piece by voice · repeat buyers who scanned the story card.

## One piece, end to end (the demo spine)

1. **Speak and snap** — voice note + 2–4 guided photos (Darpan coaches retakes).
2. **Agents draft** — Kahani story, Darpan listing, Mol price.
3. **Artisan approves** — read aloud in their language: *"Similar ikat dupattas sell for ₹2,400–₹3,100. Your cost floor is ₹1,450. I suggest ₹2,600. Haan?"*
4. **Sell everywhere** — Bazaar publishes; Pehchaan issues the QR story card.
5. **Buyer meets maker** — scans the QR, hears the artisan's greeting.
6. **Bulk inquiry** — Saudā checks capacity and floor, drafts a counter-offer, which returns to step 3. Nothing is accepted on the artisan's behalf.

## Where things are

| Thing | Location |
| --- | --- |
| Figma (design, architecture, brand) | https://www.figma.com/design/ROjqKIMjEyHnf4N363GSx2/HS-Dev — page map in `design/FIGMA.md` |

## Glossary

haan / na — yes / no (Hindi). · kargah — loom. · zari — metallic thread. · cluster — a weaving village or group of villages. · cost floor — the lowest price that pays materials, fair wages for loom hours and overheads. · market band — min / median / P90 of comparable listings. · ONDC — Open Network for Digital Commerce (Beckn protocol); DigiHaat is its own buyer app with an artisan focus. · BPP — Beckn Provider Platform (the seller side). · Truth-Lock — our name for rule 1.
