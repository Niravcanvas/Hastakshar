# Figma — HS-Dev

https://www.figma.com/design/ROjqKIMjEyHnf4N363GSx2/HS-Dev · file key `ROjqKIMjEyHnf4N363GSx2`

Built 2026-12-09, merged into three pages 2026-12-10. Pages carry no numbers. Don't add a page; add a section or a frame to one of these.

## Pages

| Page | Contents |
| --- | --- |
| Overview | Cover, index with status and open questions, research and market, then architecture (layers, one turn, lifecycle, approval gate, tables) and the demo spine |
| Brand | Four sections: **Brand guidelines** (ten 1440×900 sheets, photo library), **Design system** (brand tokens, icons, components, logo, illustration placements), **Illustrations** (frame `41:538`: wordmarks and the Open Doodles set), **Digital assets** (25 export frames named `asset/<name>`) |
| Screens | Sections: landing, buyer screens, artisan app, admin, web components. Handoff per frame: `docs/SCREENS.md` |

## Tokens

- Collections: **Core** (grey scale `gray/50…900`, used by the working pages), **Neutral** (8 warm-grey tokens), **Thread** (`thread/<indigo|lac|rose|turmeric|neem>/<tint|line|solid|ink>`), **Status** (haan, na and tints), **Spacing** (`space/4…64`, `radius/sm 4, md 8, lg 12, pill`).
- Text styles are Inter (working pages): `Display/XL, Display/L, Heading/H1–H3, Body/L, Body/M, Body/M Bold, Label/M, Caption, Eyebrow, Indic/Devanagari` (Noto Sans Devanagari). Product screens use Google Sans Flex per D-14.
- Working pages stay monochrome Inter; thread colour appears only on the Brand page and on product screens.

## Components (Brand page)

`Card/Note` (now a plain text block with a hairline; Title, Body properties; the old weave border and agent badges are retired) · `Agent/Coordinator, Kahani, Darpan, Mol, Bazaar, Saudā, Pehchaan` · `Button/Haan`, `Button/Na`, `Button/Mic`.

## Conventions

- Use variables and text styles only; no raw hex.
- New reusable pieces go into the Components frame first, then get instanced.
- Screen frames are named `A# · …` (artisan), `B# · …` (buyer), `C# · …` (admin) to match `docs/` and routes.
- When a decision in `docs/DECISIONS.md` changes, update the Overview page in the same sitting.


## Layout rule

Frames sit left to right so a laptop screen shows content without scrolling far; the Brand page stacks its four sections top to bottom. Logo assets: `apps/web/public/brand/` (mark, ink, white, app icons, animated mark). Illustration sources and changes: `apps/web/public/illustrations/LICENSE-NOTES.md`; placement rules: `docs/BRAND.md`.
