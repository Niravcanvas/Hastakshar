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

The admin reads everything and decides nothing: no screen approves, prices, publishes or accepts for a maker. The only writes are the comparables import, the wage table and showing fixtures. Sidebar: `Web/Admin sidebar` `67:1315`. Bars are plain rectangles in `thread/indigo/solid`.

| Frame | Id | Route | API | Backend |
| --- | --- | --- | --- | --- |
| C1 Dashboard | `67:1430` | `/admin` | `GET /admin/overview` | counters and median exist; stages, waiting list, attention, step times, commerce are new |
| C2 Artisans | `67:1661` | `/admin/artisans` | `GET /admin/artisans` | built; search, filters, piece counts new |
| C3 Artisan detail | `67:1832` | `/admin/artisans/[id]` | `GET /admin/artisans/{id}` | new |
| C4 Pieces | `67:2033` | `/admin/pieces` | `GET /admin/pieces` | new |
| C5 Piece detail | `67:2208` | `/admin/pieces/[id]` | `GET /admin/pieces/{id}` | new |
| C6 Truth-Lock | `67:2404` | `/admin/truth-lock` | `GET /admin/claims?evidence=none` | new |
| C7 Provenance | `67:2560` | `/admin/provenance` | `GET /admin/provenance` | new; nothing records scans yet |
| C8 Orders | `67:2745` | `/admin/orders` | `GET /admin/orders` | new; orders arrive in M4 |
| C9 Bulk requests | `67:2913` | `/admin/inquiries` | `GET /admin/inquiries` | new; requests arrive in M4 |
| C10 Comparables | `67:3098` | `/admin/comparables` | `POST /admin/comparables/import`, `GET /admin/comparables` | import built; list and coverage new |
| C11 Wage table | `67:3287` | `/admin/wages` | `GET`, `PUT /admin/wages` | new; table exists, nothing reads it yet |
| C12 Approvals log | `67:3445` | `/admin/approvals` | `GET /admin/approvals` | built; filters and search new |
| C13 Agent trace | `67:3636` | `/admin/agent-trace` | `GET /admin/agent-trace` | built; recent-turns list new |
| C14 Health | `67:3837` | `/admin/health` | `GET /readyz` | database, Redis, storage only; providers and fallbacks new |
| C15 Settings | `67:4013` | `/admin/settings` | `GET /admin/settings` | new; never returns keys |
| C6 Not allowed | `65:2369` | any `/admin` route on 403 | | |

Every new endpoint goes into `API.md` first. Lists show masked phones and no transcripts, except the approval detail, which shows what was read out and what the maker answered.

## Added artisan and mobile frames

| Frame | Id | Route | Backend |
| --- | --- | --- | --- |
| P1 Profile | `69:3094` | `/profile` | built (`GET /me`) |
| P2 My work | `69:3171` | `/profile/work` | save needs an endpoint unless `API.md` already has one |
| P3 Language | `69:3216` | `/profile/language` | existing language preference |
| P4 Voice and privacy | `69:3266` | `/profile/privacy` | static |
| P5 Help | `69:3291` | `/profile/help` | static, no audio yet |
| P6 Story cards | `69:3325` | `/profile/cards` | needs published pieces |
| P7 Sign out | `69:3364` | confirmation | built |
| S1 Order | `69:3376` | `/sales/orders/[id]` | M4 |
| S2 Bulk request | `69:3425` | `/sales/requests/[id]` | M4 |
| S3 No sales | `69:3477` | `/sales` | empty state |
| A16 Story | `69:3501` | `/pieces/[id]/story` | piece data |
| A17 Photos | `69:3526` | `/pieces/[id]/photos` | piece data |
| A18 Waiting to send | `69:3573` | `/talk/queue` | on the phone |
| B4 Mobile menu | `69:3614` | public header | |
| B5 Mobile filters | `69:3639` | `/shop` | |

## Website pages (copy in `SITE_COPY.md`)

| Frame | Id | Route | Backend |
| --- | --- | --- | --- |
| W1 v2 Landing | `74:3398` | `/` | static; replaces the first landing frames |
| W1m v2 Landing | `74:3595` | `/` | static |
| W11 Our story | `74:3814` | `/about` | static |
| W12 Journal | `74:3890` | `/journal` | static content |
| W13 Journal entry | `74:3971` | `/journal/[slug]` | static content |
| W14 Legal | `74:4040` | `/privacy`, `/security`, `/terms` | static; drafts, not reviewed by a lawyer |
| W15 Cookie settings | `74:4112` | `/cookies` | clears data on the device only |

The newsletter form has no backend and says so on submit. Smooth scrolling is on the public pages only and off with reduced motion.

## Changes to the current web app

1. `/` becomes the landing page; the language picker moves into `/signin`.
2. New routes: `/verify`, `/shop/[id]/checkout`, `/onboarding`, and the admin routes above that the app does not have yet.
3. Drop the shopping bag: checkout is one piece at a time, as the API is.

## Gaps to close before these screens are complete

1. No public signed URL for published photos.
2. No public audio of the maker's greeting; hide the listen button until there is one.
3. `/inquiries`, `/orders` and `/webhooks` return 501.
4. The API has no CORS middleware.
