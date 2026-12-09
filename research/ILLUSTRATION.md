# Crayon and pastel illustration, and a crayon wordmark

Goal (owner, 2026-12-09): hand-drawn pastel and crayon illustrations that show authenticity and human making, plus a wordmark with the same crayon or pastel texture. Brand D-14 stays: white canvas, five threads, status colours only for Haan/Na. Illustration adds warmth inside that frame; it never replaces the mark.

## API options found (standard web search, 2026-12-09; verify before relying)

| Option | Output | Fit | Notes |
| --- | --- | --- | --- |
| Recraft API | raster and SVG | Best for editable vectors | Styles include Hand-drawn, Pencil sketch, Pastel sketch, Nostalgic pastel, Pastel gradient, Grain. Docs say styles and custom styles work on the V3 family, not V4. Custom style from one reference image is possible. No "crayon" style found. Commercial licence only on paid tiers per a third-party source; confirm in Recraft's terms. About $0.08 per vector call (V3). |
| Segmind `crayon_style_lora_sdxl` | raster | Closest literal "crayon" look | Per-call pricing; raster only. |
| ModelsLab crayon / hand-drawn models | raster | Cheap, many variants | About $0.005 per call; check model licences. |
| Figma `generate_vector_illustration` / `generate_image` | vector / raster inside Figma | Good for design exploration, not a runtime API | Available to us now through the Figma MCP; fine for the illustration set in the design file. |

## Recommendation (proposed, needs owner OK)

1. **Do not call an illustration API at runtime.** A fixed, curated set of illustrations is more honest and consistent than generating pictures per user, and it avoids per-call cost and licence risk. The product shows real photos of real pieces; illustrations are brand chrome (empty states, onboarding, story page header, error pages).
2. **Generate a set once, then curate by hand**, about 12 to 20 pieces: loom, thread spools, hands at work, cloth folded, dye pots, a lamp, a village, a phone with a speech bubble, a QR tag, a seal. Source: Recraft (V3, a custom style locked from 1 to 3 reference crayon drawings) or Segmind crayon LoRA for the texture, vectorised through Recraft. Save to `apps/web/public/illustrations/*.svg` with a `LICENSE-NOTES.md` listing tool, date and licence tier for each file.
3. **Decision (owner, 2026-12-09): decorative only.** No real reference drawings now; the set is generated once (about 20 pieces), curated by hand, shipped as static SVGs. Real artists are hired after funding. Because these are AI-assisted, UI and docs must not claim the art is hand-drawn: it is a crayon *style*, and `LICENSE-NOTES.md` records tool, date and licence tier. (Superseded idea kept for later:) Prefer a real person's reference drawings to seed the style (a teammate scribbles five sketches with crayon on paper, photographed). That makes the "human made" claim true rather than decorative. Label AI-assisted files honestly in `LICENSE-NOTES.md`.
4. **Palette.** Pastels use the five thread tints only, at 100 to 300 level, on white. Illustration never uses Haan green or Na red.

## Crayon wordmark (no API needed)

Do it with code so it stays crisp, accessible text and tiny:

- Keep the wordmark as real text (Google Sans Flex, falling back to Inter) in an inline SVG so it stays selectable and translatable.
- Apply an SVG filter: `feTurbulence` (fractalNoise, baseFrequency about 0.04 for edge wobble, 0.8 for grain) feeding `feDisplacementMap` (scale 1.5 to 2.5) for the uneven crayon edge, then `feComposite` with a second high-frequency noise as an alpha mask for the waxy speckle.
- Variants: ink on white (default), five-thread tint stroke version for large hero use only. Static fallback SVG with the filter baked into paths for places that cannot run filters (favicons, email, OG image).
- Motion: the existing "loom" animation can reveal the wordmark with a stroke-dashoffset on a masked version; respect `prefers-reduced-motion`.
- Minimum size: below 24 px height use the plain wordmark with no filter.

## Next steps

- [ ] Owner decides: curated static set (recommended) or runtime generation.
- [ ] Owner or a teammate provides 3 to 5 real crayon sketches as style reference (optional but recommended).
- [ ] Generate the illustration set in the Figma file (Logo and Design system pages) with the Figma generator, curate, export to `apps/web/public/illustrations/`.
- [ ] Update `docs/BRAND.md` and Figma Design system page once approved.

## Decision (owner, 2026-12-10)

Use Open Doodles (CC0) for illustrations; no image generation. The scripted crayon pictures were rejected and removed; the wordmark is the Google Sans Flex shape with a soft powder texture in black (no colour, no crayon streaks), exported from Figma (the generator script is gone). This replaces the recommendations above. Not yet used by any screen.
