# Frontend QA: Liquid Glass refinement (2026-12-15)

## Diagnosis (before)

Screenshots `_g-hero-refract.png`, `_g-hero.png`, `_g-cta-zoom.png`,
`_g-map-refract.png` (pre-existing) showed flat frosted pills everywhere.
Live diagnosis on this Windows + Chrome 158 machine found:

- H3 CONFIRMED (primary): `prefers-reduced-transparency: reduce` is true by
  default here, and `LiquidGlass` checked it once at mount, so no SVG filter
  was ever created (0 filters in DOM, CTA backdrop was the 16px blur
  fallback). CDP `emulateMedia` does not flip this query in this Chrome
  build; diagnosis used a test-harness-only `matchMedia` override.
- H4 DISPROVEN: with the preference emulated off, filters registered and the
  CTA backdrop became `url(#lg-…) blur(1.5px) …`. The SVG pipeline works.
- H1 CONFIRMED: the hero CTA sits over uniform plaster `#E8EBE9`; the
  Three.js city is off to the right. Nothing detailed exists behind the CTA
  for refraction to bend, even with the filter engaged
  (`glass-diag-hero-refracting.png` looks identical to the fallback shot).
- H2 CONFIRMED: the tint span (ink 0.90 alpha, light 0.58) sat above the
  backdrop layer and washed the displacement out.
- H5 CONFIRMED: the button preset used the weakest refraction (6).

## Fix / lab verdict

Dev-only lab at `/glass-lab` (DEV builds only; absent from the production
bundle) compared A = previous material, B = requested 21st designali
component (unavailable: free quota exhausted, retrieval refused), C =
improved optical material, D = frosted fallback, over a high-contrast
pattern, a fake map, the real Three.js city, and solid plaster.
Iter-2 C won: visible rim bend of the red diagonal/grid through the light
pill, readable text over the dark city and map (`glass-lab-pattern.png`,
`glass-lab-city.png`). Ported to production unchanged:

- Fixed SDF edge falloff; neutral displacement outside the shape.
- Near-clear tint layer while refracting (`--glass-*-tint-on`: light 0.38,
  ink 0.55, night 0.38 after iteration 2) so the interior stays readable
  but the bent background shows through.
- Layered specular: directional top sheen + rim shadow, restrained.
- Stronger presets (button 6->18 refraction, bezel 10->22; nav/control/panel up).
- Live preference handling: `prefers-reduced-transparency` is listened to,
  not sampled once; `html[data-glass="reduced"|"enhanced"|"system"]`
  overrides for users whose OS reports reduce but who want the material.
- `forced-colors`: backdrop filter removed, solid fallback remains.

## After (evidence in `docs/qa/screenshots/`)

- `glass-prod-hero.png`: glossy ink/light CTAs with sheen and rim (hero is
  over plaster, so specular carries it; refraction shows where detail
  exists behind the glass).
- `glass-prod-map.png`: inspector panel translucent over the live Leaflet
  map, roads visible through it, chips readable.
- `glass-prod-closing.png`: light CTA over the night section, readable.
- `glass-prod-mobile-hero.png`, `glass-prod-mobile-planner.png`: 390px
  layouts intact, CTAs and planner bar readable.
- `glass-prod-fallback-reduced.png`: `data-glass=reduced` drops all filters
  (6 -> 0) and restores the opaque frosted fallback; removing it restores
  refraction. Verified live, not just screenshotted.
- `glass-prod-focus.png`: keyboard focus lands on the hero CTA with the
  double-ring focus style.
- Production build green (`npm run build`), unit tests 11/11 (`npm test`).
- Browser console clean during the QA pass (0 errors, 0 warnings).

## Performance note (8GB laptop)

Measured cost is bounded by construction: one small cached displacement
field per distinct size (cap ~40), filters only on the handful of selective
surfaces (home 6, dashboard 5 live filter elements; lab page 27 across 28
specimens). No extra WebGL contexts, no continuous rendering added by the
material, Three.js city untouched. FPS was not formally measured; do not
quote a 60 FPS claim from this pass.

## Previewing the full material on this Windows laptop

Chrome follows the Windows transparency setting. Enable
Settings > Accessibility > Visual effects > Transparency effects, or set
`document.documentElement.dataset.glass = 'enhanced'` in devtools on the
page. The shipped UI respects the OS preference by default; there is no
in-app toggle in this pass.

## Independent visual QA + iteration 2

A read-only `@UI Designer` pass over the screenshots returned a mixed
verdict: PASS on lab-pattern, hero CTA (qualified), closing, mobile,
fallback and focus; FAIL on lab-city (no visible rim displacement over the
pale city) and on the map toolbar chips (read as solid black). Overall:
"polished frosted/tinted pills, not convincing optical glass except
localized lab-pattern refraction." Defects called out: sheen too broad and
metallic, ink tint too opaque, light secondary fully opaque white, focus
ring too pale (plaster inner ring on plaster background).

Iteration 2 (response, re-captured in `glass-lab2-full.png` and
`glass-prod-map2.png`):

- Presets raised again (button refraction 18 / bezel 22; nav 18/22,
  control 16/20, panel 14/20) and default blur lowered to 0.8px.
- Sheen narrowed and softened (0.22 alpha peak fading by 38%; bottom rim
  0.10 fading by 18%).
- Tint-on lowered: light 0.38, ink 0.55, night 0.38.
- Focus ring strengthened: white inner ring + 5px ink outer ring.
- Lab column A (production material) now visibly bends the grid/red
  diagonal at the rims of both pills, clearly distinct from the frosted
  column D.

Honest remaining limitation: over the pale Three.js city and on the dark
ink map-toolbar chips, displacement stays subtle at production sizes. The
ink chips keep a 0.55 tint because white label text must stay readable over
any map content; they read as tinted glass rather than a clear lens. The
hero CTA over uniform plaster likewise cannot show refraction (H1);
specular and rim carry it there.

## Not verified in this pass

- No-WebGL behaviour of the logo reveal (static `BrandMark` fallback was
  seen working in production shots; a forced no-WebGL run was not captured).
- Reduced-motion emulation screenshot (global reduced-motion CSS kill-switch
  is pre-existing and unchanged).
- Formal frame-time measurement (see performance note).

## Phase 2.3 live-integration E2E (2026-12-15)

Real-browser Playwright run against live servers (geo :8001 cache-warm,
ml-ai :8000, Vite :5175): Landing -> Real satellite -> Delhi -> Run
satellite analysis -> /dashboard (Observed satellite, polygons) ->
NDVI layer switch -> zone dossier -> planner shortlist + JSON export ->
demo return. Screenshots: docs/qa/phase23-live-desktop.png,
phase23-layer-ndvi.png, phase23-dossier-desktop.png,
phase23-live-mobile.png (390x844). Export
docs/qa/phase23-planner-export.json verified: data_mode=live,
scientific_metadata.thermal_scene_id=LC08_L2SP_147040_20261031_02_T1.
Demo return 2616 ms; final segment console/page errors: none.

Bugs found by this E2E and fixed: (1) ml-ai geospatial timeout 40s too
small for cold Delhi processing (504 at 42.6s) -> default 120s.
(2) HeatMap white-screen ReferenceError (isSynthetic undefined; core
layer definitions missing) -> added definitions, re-verified visually
above. Browser cached-live timing not captured (script error after
steps); cached geo direct Delhi live measured 0.2s.
