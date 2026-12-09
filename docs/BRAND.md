# Brand

Five threads on a white cloth (decision D-14). Live tokens and samples: Figma **Brand** page, Design system section. This file is the written spec.

The pitch deck still uses an older look and must be re-skinned to this before judging.

## Idea

A plain white cloth with five coloured threads. The interface is white, warm grey and ink. Colour never decorates; it identifies. Figma and Google work the same way: several brand hues live in the logo, illustration and data, while the working UI stays neutral and each colour has one job.

## Name and mark

- Wordmark `hastakshar`, always lowercase ink, never coloured. Companion line: हस्ताक्षर · the maker's signature.
- Mark: five rounded vertical bars (the weft threads). Full colour on white; one-colour ink for stamps, small sizes and dark backgrounds. The bars alone are the app icon.
- Agent names keep diacritics in display (Saudā) and drop them in code (`sauda`).

## Colour

Built in OKLCH, exported as hex. Tokens in Figma collections **Neutral**, **Thread**, **Status**.

**Neutrals (warm grey, about 92% of any screen)**

| Token | Hex | Use |
| --- | --- | --- |
| `neutral/canvas` | `#FFFFFF` | Page background |
| `neutral/surface` | `#FAF9F8` | Panels, table stripes |
| `neutral/sunken` | `#F3F2F0` | Inputs, code, wells |
| `neutral/line` | `#E4E3E0` | 1 px borders and dividers |
| `neutral/line-strong` | `#CFCDCA` | Input borders, secondary buttons |
| `neutral/muted` | `#77746F` | Captions, metadata |
| `neutral/body` | `#423F3B` | Body text |
| `neutral/ink` | `#100F0D` | Headings, primary button, wordmark |

**Threads (about 2%; identity only)**: four roles each, `thread/<name>/<role>`.

| Thread | tint | line | solid | ink (text on tint) | Used for |
| --- | --- | --- | --- | --- | --- |
| indigo | `#F3F5FE` | `#D5DCFF` | `#524CE3` | `#3E4292` | links, focus ring, first chart series |
| lac | `#F8F3FF` | `#E5D6F9` | `#9554D2` | `#5E3685` | second series |
| rose | `#FEF2F7` | `#FAD1E1` | `#D24E91` | `#7E2754` | third series |
| turmeric | `#FAF5EA` | `#ECDDB9` | `#E8B616` | `#614900` | highlights |
| neem | `#EAF9F9` | `#B8E9E8` | `#009A9A` | `#005959` | fourth series |

Ink on tint is 7.5–8.4:1 for every thread. Solid thread colour is for dots, marks, chart fills and 1 px lines, never body text.

**Status (the only green and red in the product)**: `status/haan` `#05893E` (4.5:1 on white), `status/haan-tint` `#E8F9EB`, `status/na` `#C9302D` (5.3:1), `status/na-tint` `#FEF0EE`. Waiting is neutral grey with a clock icon. No thread uses green or red hues.

### Rules

1. One primary action per screen, always ink. Thread colours are never button fills.
2. Thread colour appears as a 1 px line, a chart mark or a status dot in data; never as a page, header or card background.
   No tags or chips: craft names and other labels are plain text. Filters are text with an underline on the selected one.
3. No more than two threads on screen at once, except charts (up to five series, in the order above).
4. Haan, Na and Waiting always carry an icon and a word as well as colour. Haan is the ink button with a check; green and red appear on icons, text and result tints.
5. Radius 4 px, borders 1 px, no shadows except a 1 px line on floating menus. Spacing in multiples of 4.

## Type

| Role | Typeface | Notes |
| --- | --- | --- |
| Latin UI, headings, body | **Google Sans Flex** (SIL OFL, open source since Nov 2025) | Inter as fallback and for engineering docs and Figma working pages |
| Indic scripts | **Noto Sans** per script (Devanagari, Tamil, Bengali, Telugu, Odia, Gujarati…) | +1 px size and line-height 1.6 so scripts match Latin; Google Sans Flex has no confirmed Indic coverage |
| Numbers | Tabular figures | Prices as `₹` with Indian grouping (₹1,25,000) |

Scale: display 40/48, H1 28, H2 20, body 16 (artisan screens 18 minimum), small 13. Weights Regular, Medium, SemiBold only.

## Icons

Lucide (ISC licence), 24 px grid, stroke 1.75 (1.5 at 16 and 20 px), round caps and joins. SVG imports, tree-shaken; no icon font. Sizes 16 / 20 / 24 / 32. Ink for actions, muted for passive, status colour only on Haan (check), Na (x) and Waiting (clock, grey). Agents: Coordinator `route`, Kahani `book-open`, Darpan `aperture`, Mol `scale`, Bazaar `store`, Saudā `handshake`, Pehchaan `badge-check`. An icon never stands alone on artisan screens: it always has a word in the artisan's language and a spoken prompt. Full set (52) on the Figma Brand page.

## Voice and tone

- Plain, warm, respectful. "Your cost floor is ₹1,450", not "Optimized pricing insight".
- Address artisans as the expert: ask, don't instruct.
- End every commitment with the question: "Haan ya na?"
- No internal names to artisans (not "Truth-Lock": say "Only what's true").

## Artisan app UX rules

- Voice first: an 80 px mic is the primary action on every artisan screen; text is optional.
- Haan / Na buttons 64 px, icon + word + language label.
- Every proposal is a card that matches exactly what is read aloud (price, qty, deadline).
- Touch targets at least 48 px; one-handed at 360 px width; offline pill "Saved on phone · will send".
- Body text at least 18 px, contrast at least 7:1.

## Wordmarks and illustration

- Wordmark: plain solid ink (`apps/web/public/brand/wordmark.svg`). No texture or colour.
- Multi-script wordmark (`wordmark-multiscript.svg`): Latin plus the name written in Devanagari, Bengali, Gujarati, Gurmukhi, Odia, Tamil, Telugu, Kannada and Malayalam. For brand and about surfaces, at least 480 px wide. The spellings need a native-reader check before public use.
- Illustration: Open Doodles (CC0) only on 403, 404, "no pieces yet" and empty shop. One per screen, at most 240 px wide, decorative. Never on talk, proposal, Haan/Na, price, photo or product screens.

## Photography and digital assets

- Real hands, real tools, natural light; the maker looks at the work. Colour comes from the material, never a filter.
- Product pixels are never generated, retouched or recoloured. Stock photos are mood only: no names, places or claims, and never in a listing or story card.
- Four layouts: full photo with a dark fade, split, framed, type only. Margin 8% of the short side; one headline, one action.
- Kit: `brand/` (guidelines PDF, exports, photos) and the Figma **Brand** page.
