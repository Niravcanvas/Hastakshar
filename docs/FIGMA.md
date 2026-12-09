# Figma — HS-Dev

https://www.figma.com/design/ROjqKIMjEyHnf4N363GSx2/HS-Dev · file key `ROjqKIMjEyHnf4N363GSx2`

Built 2026-12-09. Pages carry no numbers.

## Pages

| Page | Contents |
| --- | --- |
| Overview | Cover, index with status and open questions, research and market (stats, users, landscape, edge, tech checked) |
| Design system | Brand (mark, neutrals, thread ramps, status, samples, rules), Icons (52 Lucide components, decision states, agent glyphs), Components |
| Architecture & Flows | System layers, one turn, piece lifecycle, approval gate, core tables; demo spine A/B/C |
| Screens | Artisan PWA, buyer storefront, story card, admin console, one frame each with its brief |
| Illustration | Wordmarks and the Open Doodles set |
| Brand guidelines | Ten 1440×900 sheets and the photo library |
| Digital assets | 25 export frames named `asset/<name>` |

## Tokens

- Collections: **Core** (grey scale `gray/50…900`, used by the working pages), **Neutral** (8 warm-grey tokens), **Thread** (`thread/<indigo|lac|rose|turmeric|neem>/<tint|line|solid|ink>`), **Status** (haan, na and tints), **Spacing** (`space/4…64`, `radius/sm 4, md 8, lg 12, pill`).
- Text styles are Inter (working pages): `Display/XL, Display/L, Heading/H1–H3, Body/L, Body/M, Body/M Bold, Label/M, Caption, Eyebrow, Indic/Devanagari` (Noto Sans Devanagari). Product screens use Google Sans Flex per D-14.
- Working pages stay monochrome Inter; thread colour appears only on the Brand section and on product screens.

## Components (page 02)

`Card/Note` (now a plain text block with a hairline; Title, Body properties; the old weave border and agent badges are retired) · `Agent/Coordinator, Kahani, Darpan, Mol, Bazaar, Saudā, Pehchaan` · `Button/Haan`, `Button/Na`, `Button/Mic`.

## Conventions

- Use variables and text styles only; no raw hex.
- New reusable pieces go into the Components frame first, then get instanced.
- Screen frames are named `A# · …` (artisan), `B# · …` (buyer), `C# · …` (admin) to match `docs/` and routes.
- When a decision in `docs/DECISIONS.md` changes, update page 03/04 in the same sitting.


## Layout rule

Pages are laid out left to right, in columns, so a laptop screen shows content without scrolling down. The Design system page holds Brand, Icons, Components and Logo (forms, app icon, colour versions, clear space, animation storyboard). Logo assets: `apps/web/public/brand/` (mark, ink, white, app icons, animated mark).

## Illustration page

Page `Illustration` (frame `41:538`): our wordmark, the multi-script wordmark and 13 Open Doodles drawings (CC0, accents recoloured to thread colours), imported from `apps/web/public/` as editable vectors. Sources and changes: `apps/web/public/illustrations/LICENSE-NOTES.md`.

The `Design system` page has an `Illustration` frame showing the four approved placements and their rules (see `docs/BRAND.md`).
