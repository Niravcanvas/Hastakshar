# Contributing

## Invariants (never break)

1. **Truth-Lock.** No listed attribute without evidence (photo, measurement or the artisan's words). Never generate or "enhance" the pixels of a product. `truth_lock_passed` is computed, never defaulted to true.
2. **Approval gate.** No price, publish, quantity, discount, deadline, order acceptance or counter-offer takes effect without an `approved` proposal whose payload hash matches what is executed. Negation is checked before affirmation; unclear means ask again. Never loosen the classifier or bypass the gate.
3. **Scoped data access.** Every data function an agent or route can call takes `artisan_id` and filters by it. No raw SQL from agents. Approvals and completed orders are append-only; orders only move forward.
4. **Numbers come from code.** Cost floor, market band, suggested price, capacity and counter-offer terms are computed by pure functions with tests; the model only extracts inputs and words the reply.
5. **Never below the floor.** No quote, discount or counter-offer below the artisan's cost floor (bulk: below floor × 1.15).
6. **No secrets in git.** Keys only in `.env` (gitignored). Mask secrets in any output.
7. **No dummy data in product paths.** Pages and routes read real data and show honest empty states. Test doubles live only in `tests/`; development fixtures only in `apps/api/scripts/dev_fixtures.py`, flagged `is_fixture`.
8. **Honest claims.** Docs and UI describe what is built. Mocks are labelled in the UI, the API (`"mock": true`) and the docs.

## Voice and language

- Replies to artisans: short, in the artisan's language, read-aloud friendly, numbers spoken clearly.
- Store native text and normalized English side by side; keep craft terms (jamdani, ikat, zari).
- Never assume Hindi.

## Verification

```bash
make verify
```

Guardrail tests (approval and hash binding, cost floor, capacity, scoped data, Truth-Lock) must pass on every change and may only be strengthened.
