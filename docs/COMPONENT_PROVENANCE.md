# Component provenance

Short record of what was reused, what was attempted, and where the licence lives.
Full licence texts: `frontend/THIRD_PARTY_NOTICES.md`.

## Liquid Glass material (`frontend/src/components/ui/LiquidGlass.jsx`, `GlassButton.jsx`)

- Baseline technique adapted from the 21st.dev component
  "Apple Tahoe Liquid Glass Button" by jahed (Moderato),
  https://21st.dev/@jahed/components/apple-tahoe-liquid-glass-button
  (credited in the `LiquidGlass.jsx` header). The adaptation replaces the
  squircle tessellation with an analytic rounded-rect SDF displacement field,
  removes springs/dispersion/overlay canvas, and maps tones to the Survey
  Plate tokens in `frontend/src/index.css`.
- 2026-12-15 refinement: the requested 21st.dev component
  "Liquid Glass Button" by designali-in (component id 3166,
  https://21st.dev/@designali-in/components/liquid-glass-button) was located
  via the authorized 21st MCP `find`, but retrieval returned
  `locked: true, reason: retrieval_limit_reached` (free quota exhausted,
  reset 2026-12-16). No code was retrieved, purchased, bypassed, or copied.
  The improvement below is original work on the existing SVG displacement
  pipeline, validated in the dev-only lab (`/glass-lab`, DEV builds only).
- Refinement changes: fixed SDF edge falloff (neutral field outside the
  shape), near-clear "tint-on" layer while refracting
  (`--glass-*-tint-on` tokens), layered specular sheen + rim shadow spans,
  stronger `GLASS` presets, live `prefers-reduced-transparency` listening,
  and an `html[data-glass]` override (`system` / `enhanced` / `reduced`).

## Logo reveal (`frontend/src/components/brand/GlassReveal.jsx`, `glassRevealEngine.js`)

- Adapted from https://github.com/zanwei/glass-icon-reveal (`index.html`),
  MIT Licence, Copyright (c) 2026 Zanwei Guo. Licence verified against the
  upstream repository file on 2026-12-15; full text in
  `frontend/THIRD_PARTY_NOTICES.md`.
- Adaptations: texture size 1024 -> 512, editor UI / presets / uploads /
  export / localStorage removed, `frameAt` offset from `P.offset`,
  `dispose()` deletes GL resources before `loseContext()`.

## Other credited components (unchanged in this pass)

- `Reveal.jsx`: Magic UI blur-fade. `Segmented.jsx`: Cult UI halo-segmented.
  Credits retained in their file headers; not re-fetched or modified here.

## Explicitly not used

- designali-in Liquid Glass Button (quota-gated, see above). No other
  21st / Aceternity / Magic UI code was fetched or copied in this pass.
