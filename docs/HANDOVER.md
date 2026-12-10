# Handover, 10 December 2026

Read this first. [ROADMAP.md](ROADMAP.md) has the item-by-item status.

## Set up

Clone fresh. The history was rewritten, so an older copy will not pull cleanly.

```bash
cp .env.example .env
make up
make migrate
```

`make migrate` needs `uv` and applies everything up to `0005_whatsapp.sql`. For work outside Docker, run `npm install` in `apps/web`, then `make dev`. `.env` is not in git: fill in your own keys or get them from the owner privately.

Checks: `make verify`. Some tests only run against Postgres: set `TEST_DATABASE_URL` to an empty database, because one test expects it to be empty. `make test-db` points at the development database by default, so set the variable first.

A fresh clone has no test database. Create it once:

```bash
docker compose exec -T db psql -U hastakshar -d hastakshar -c 'CREATE DATABASE hastakshar_test'
```

CI has no Postgres, so the database tests are skipped there and a green run says nothing about the SQL. Run them locally before changing approval code, queries or migrations.

## What works in code

- Phone sign-in (demo OTP, Twilio or MSG91), onboarding, photos and story. Price and publish each wait for a spoken or tapped haan, and publishing signs the provenance record.
- Storefront, story page with QR code, and Razorpay test-mode checkout. A paid order waits for the maker to ask for it, hear it and accept.
- WhatsApp channel. A haan counts only if it was sent after the summary reached the chat. See [WHATSAPP.md](WHATSAPP.md).
- ONDC sandbox, a labelled mock, off by default. See [ONDC.md](ONDC.md).
- Installable web app with an offline page and queued voice turns.

## Never run for real

None of these has been tried against the live service: Gemini, Razorpay, Twilio, MSG91, R2, WhatsApp, ONDC. The web app has not been installed on a phone, and the QR code has not been scanned with one. Treat all of it as untested until you have keys.

## Fix before deploying

1. **Upgrade Next.js.** 16.2.6 has critical advisories (`npm audit` in `apps/web`).
2. **Hide the cost floor from buyers.** The public piece and story responses include `cost_floor_inr` and the market band (`serialize_piece` in `apps/api/app/deps.py`).
3. **Refunds do not exist.** A paid order the maker declines has to be refunded by hand.
4. **A failed WhatsApp turn is dropped**, not retried. Details in [WHATSAPP.md](WHATSAPP.md).

## Still to do

- Run each integration with real keys and fix what breaks.
- Bulk inquiry and counter-offer end to end, admin console figures, comparables data.
- Native speakers to check the non-English strings, the spoken number words and the approval word list.
- English copy has had a plain-language pass; the other six languages have not.
- Deploy, demo script, rehearsal.
