# Screens: build handoff

Figma `HS-Dev`, page **Screens** (`2:6`). Open a frame with `?node-id=<id with - instead of :>`. Visual rules: `BRAND.md`. HTTP shapes: `API.md`.

Names, prices and rows on the frames are sample content. Pages read real data and show the empty or error state when there is none.

## Shared

- **Web components** section: `Web/Button/primary` `62:448`, `secondary` `62:450`, `Web/Field` `62:452`, `Web/Header desktop` `62:456`, `mobile` `62:475`, `Web/Footer desktop` `62:488`, `mobile` `62:512`, `Web/Piece card` `62:536`. Haan `3:133`, Na `3:139`, Mic `3:146` (Brand page).
- Text styles `Product/Display, H1, H2, H3, Body L, Body, Body Medium, Small, Caption` (Google Sans Flex; Noto Sans for Indic scripts, line height 1.6).
- Page padding: 120 px desktop, 20 px mobile. Section spacing 104 / 48. Radius 4.
- Landing, product, checkout, inquiry and verify have desktop and mobile frames; build one responsive page for each pair.
- Photos on marketing pages are stock (`brand/photos/CREDITS.md`). Product photos are only ever the maker's own.

## Buyer (public)

| Frame | Id | Route | API | States | Backend |
| --- | --- | --- | --- | --- | --- |
| W1 Landing | `63:451`, `63:606` | `/` | none | static | none needed |
| B3, B2 Shop | `4:901`, `4:896` | `/shop` | `GET /public/pieces` | loading, results, filtered to nothing, unavailable | built |
| W2 Shop empty | `64:1238`, `64:1285` | `/shop` | same | nothing published | built |
| W3 Product | `64:569`, `64:669` | `/shop/[id]` | `GET /public/pieces/{id}` | loading, 404 | built, no public photo URL (gap 1) |
| W4 Checkout | `64:763`, `64:814` | `/shop/[id]/checkout` | `POST /public/checkout` | field errors, submitting, unavailable | not built (M4) |
| W5 Order created | `64:859` | same route, after success | response of the above | test mode | not built (M4) |
| W6 Bulk inquiry | `64:880`, `64:949` | `/inquiry?piece=` | `POST /public/inquiries` | field errors, rate limited | not built (M4) |
| W7 Inquiry sent | `64:1012` | same route, after success | | | not built (M4) |
| W8, B1 Story | `64:1035`, `4:891` | `/story/[id]` | `GET /public/story/{id}` | verified, 404 until signed | built, no maker audio (gap 2) |
| W8m Signature fails | `64:1105` | same | `verified: false` | warning above the record | built in API |
| W9 How verified | `64:1136`, `64:1190` | `/verify` | `GET /public/provenance/key` | key unavailable | built |
| W10 Not found | `64:1326` | `not-found` | | | |

## Artisan app (390 × 844, voice first)

All use the session token. Spoken replies come from `POST /turn`; the frame text is Hindi sample copy and goes through `lib/i18n`.

| Frame | Id | Route | API | Backend |
| --- | --- | --- | --- | --- |
| A1 Language | `4:861` | `/signin` step 1 | none | |
| A0 Phone | `65:1412` | `/signin` step 2 | `POST /auth/otp/request` | built |
| A0b Code | `65:1442` | `/signin` step 3 (demo-mode notice when `mock: true`) | `POST /auth/otp/verify` | built |
| A0c Onboarding | `65:1473` | `/onboarding`, five questions | `POST /turn`, `PATCH /me` | no onboarding agent yet (M3) |
| A2 Talk | `4:866` | `/talk` | `POST /turn`, `GET /proposals/pending` | built |
| A7 Listening | `65:1504` | `/talk`, recording (25 s limit) | | |
| A8 Did not hear | `65:1551` | `/talk`, `needs: "repeat"` or `"type_instead"` | | |
| A9 Offline | `65:1596` | `/talk`, offline queue | | web only |
| A3 Photo coach | `4:871` | `/talk/photos` | upload URL, `POST /pieces/{id}/photos` | built |
| A10 Retake | `65:1649` | `/talk/photos`, `needs: "photo_retake"` | `POST /turn` | built |
| A4 Price proposal | `4:876` | `/talk/proposal` | button decision on `POST /turn` | built |
| A12 Publish proposal | `65:1750` | `/talk/proposal`, kind `publish` | same | built |
| A14 Bulk offer | `65:1832` | `/talk/proposal`, kind `counter_offer` | same | Saudā not built (M4) |
| A13 Published | `65:1795` | after a `publish` approval | QR payload from Pehchaan | card image not drawn yet |
| A5 My pieces | `4:881` | `/pieces` | `GET /pieces` | built |
| A15 No pieces | `65:1877` | `/pieces`, empty | | |
| A11 Piece detail | `65:1693` | `/pieces/[id]` | `GET /pieces/{id}` | built |
| A6 Sales | `4:886` | `/sales` | `GET /orders`, `GET /inquiries` | not built (M4) |
| Profile | no frame; reuse the A11 row list | `/profile` | `GET`, `PATCH /me` | built |

## Admin (1440, admin phones only)

| Frame | Id | Route | API | Backend |
| --- | --- | --- | --- | --- |
| C1 Overview | `4:906` | `/admin` | `GET /admin/overview` | built |
| C2 Approvals log | `65:2144` | `/admin/approvals` | `GET /admin/approvals` | built |
| C3 Artisans | `65:2210` | `/admin/artisans` | `GET /admin/artisans` | built |
| C4 Comparables | `65:2264` | `/admin/comparables` | `POST /admin/comparables/import` | built; page missing. Add a nav item |
| C5 Agent trace | `65:2308` | `/admin/agent-trace` | `GET /admin/agent-trace` | built |
| C6 Not allowed | `65:2369` | any `/admin` route on 403 | | |

## Changes to the current web app

1. `/` becomes the landing page; the language picker moves into `/signin`.
2. New routes: `/verify`, `/shop/[id]/checkout`, `/onboarding`, `/admin/comparables`, `/admin/agent-trace`.
3. Drop the shopping bag: checkout is one piece at a time, as the API is.

## Gaps to close before these screens are complete

1. No public signed URL for published photos.
2. No public audio of the maker's greeting; hide the listen button until there is one.
3. `/inquiries`, `/orders` and `/webhooks` return 501.
4. The API has no CORS middleware.
