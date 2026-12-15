# HEATMAP AI Design System - THERMAL ATLAS

Spatial intelligence for a cooler world.

This document is the source of truth for the frontend redesign. It records the
direction, the tokens, and the reasoning behind each major visual decision.

## 1. Direction

THERMAL ATLAS is an urban heat intelligence instrument, not a generic SaaS
dashboard. It borrows the precision of a cartographic atlas, the material
calm of high-end architectural visualisation, and the density of a scientific
console.

Mood in three words: **precise, atmospheric, civic-scientific**.

The interface has one job on the landing page: make the urban heat problem
visible and desirable to explore. Everywhere else it has a second job: let an
analyst move between map, metrics and interventions without losing context.

What this is not: a beige editorial site, a purple AI gradient template, a
bento grid of identical cards, or a cyberpunk arcade.

## 2. Brand reasons (one line each)

- **Palette**: obsidian and graphite mirror a night-time thermal instrument;
  thermal orange marks heat and priority, cooling teal marks intervention.
- **Typeface**: Geist is a contemporary grotesque built for interfaces; Inter
  keeps body text neutral; JetBrains Mono makes measurements read as readings.
- **Grid**: a faint survey grid signals geographic and scientific framing.
- **Glass**: floating layers (navigation, map dock, inspectors) sit above the
  page, so only they get real blur. Surfaces stay solid and readable.
- **Glow**: thermal and cooling glows appear only where data drives them
  (heatmap circles, primary action), never as decoration on every card.
- **Radius**: 8 for controls, 12 for buttons and inputs, 16 for panels, 24 for
  hero and media. Pills are reserved for status and the priority ring.

## 3. Color

| Token | Hex | Role |
| --- | --- | --- |
| obsidian | #080A0D | page background |
| graphite | #14181E | panel surface |
| carbon | #1B2027 | raised surface |
| titanium | #292F38 | borders, dividers |
| steel | #3A424D | strong borders |
| porcelain | #F2F5F7 | primary text |
| mist | #A7B0BC | secondary text |
| fog | #7E8794 | muted labels (not body text) |
| thermal 500 | #FF693D | heat, priority, primary action |
| ember | #E5462B | critical heat |
| cooling / frost 500 | #36C8AE | interventions, focus, success |
| frost 300 | #8FE3D3 | soft cooling text |
| electric | #7FA8C9 | reserved data hue |

Rules:

- Two accents, not ten. Orange carries heat and primary action, teal carries
  everything that is cooling, interactive or successful.
- Never orange for ordinary borders or every heading.
- Text contrast: primary #F2F5F7 on #080A0D is ~18:1. Secondary #A7B0BC is
  ~8:1. Muted #7E8794 is ~4.6:1 and only used for small non-essential labels.
- Thermal ramp for data: #36C8AE → #E8C547 → #FF9F45 → #FF693D → #E5462B.

## 4. Typography

- Display: **Geist** (fallback Inter)
- Body: **Inter**
- Data: **JetBrains Mono**

Scale (fluid where noted):

| Role | Size | Treatment |
| --- | --- | --- |
| Hero display | clamp(2.6rem, 6vw, 4.6rem) | 500-600 weight, tracking -0.04em, line-height 0.98 |
| Section title | clamp(1.8rem, 3vw, 2.6rem) | 550 weight, tracking -0.03em |
| Card title | 1.125-1.5rem | 550 weight |
| Body | 0.9375-1rem | line-height 1.6, color mist |
| Label / eyebrow | 0.625rem | mono, uppercase, tracking 0.16-0.22em |
| Measurement | 0.75-2rem | mono, tabular numbers |

Rules: one display face, one body face, one data face. No all-caps headlines.
No mono for paragraphs. Uppercase tracking only on short labels.

## 5. Layout and spacing

- Content container: max 1500px, 16px gutters mobile, 24px tablet, 32px desktop.
- Spacing scale: Tailwind 4px base. Section rhythm 64px mobile / 96px tablet /
  128px desktop. Component padding 16/20/24.
- Landing uses a 12-column mental grid with deliberate asymmetry (7/5 hero,
  5/7 feature splits). Dashboards use a 2-column workspace: map dominant,
  ranking sidebar, detail below.
- Minimum readable measure: 60-72 characters for body copy.
- Responsive checkpoints: 1440, 1280, 1024, 768, 390, 375.

## 6. Elevation

1. **Base**: obsidian with survey grid and faint thermal/cool washes.
2. **Panel**: graphite gradient, hairline border, no blur.
3. **Raised**: carbon inset or bordered sub-card.
4. **Floating**: true glass with blur, used for navigation, map controls and
   contextual inspectors only.

Shadows are elevation markers, not decoration. No glow on static cards.

## 7. Glass rules

- Maximum two glass elements visible at once; never navigation plus cards plus
  dialogs plus sidebar.
- Real glass = `glass-float`: translucent graphite, 18px blur, saturated
  backdrop, 1px specular top edge, deep soft shadow.
- Always pair with a near-opaque background fallback. Text must hit 4.5:1 on
  the composed surface, not the ideal one.
- Never put a glass panel over the map. Map overlays use compact solid docks.

## 8. Motion

- Durations: 150ms micro, 250ms standard, 400ms reveal, 900ms hero.
- Easing: `cubic-bezier(0.16, 1, 0.3, 1)` for entrances; standard ease for
  state changes. Springs only for shared-layout indicators.
- Intentional motion only: hero reveal, scroll-driven camera stages, section
  reveals, map fly-to on selection, inspector transitions, chart entrance,
  loading states, button press feedback.
- No infinite decorative loops except a true loading indicator or the hero's
  slow camera drift, which pauses off-screen.
- `prefers-reduced-motion`: disable Lenis, camera animation, reveals and
  count-ups. Content renders in its final state.
- Lenis is scoped to the landing page. Map, dialogs and internal scroll
  regions are marked `data-lenis-prevent`.

## 9. Data visualisation

- Every chart answers a question stated in its title.
- Thermal ramp for heat, teal for cooling, never rainbow.
- Always label synthetic demo values. Never imply satellite observations.
- Priority score is not temperature; the map legend says "Heat priority".
- Charts are never decorative: no fake sparklines, no invented trends.

## 10. Iconography

Lucide only, 1.6 stroke, sizes 12/14/16/18/20. No emoji anywhere in the UI.
Icons are paired with text except where an accessible label is provided.

## 11. Voice and content

Short declarative sentences. Measurements with units. No AI buzzwords
(seamless, powerful, revolutionary, next-generation). No em dashes in UI copy.
Honest about limits: synthetic demo data, rule-based scoring, land-surface
temperature is not air temperature.

## 12. Accessibility

- WCAG AA contrast for all text and meaningful UI.
- Visible focus ring: 2px cooling teal, 3px offset.
- Keyboard reachable: nav, map controls, region list, filters, shortlist,
  export, dialogs. Escape closes overlays.
- The map is never the only way to reach zone data: the ranking list and
  analysis routes carry the same information.
- Status uses text plus colour, never colour alone.
- Touch targets at least 44px on mobile.

## 13. Rejected directions

- Beige, cream and peach editorial themes.
- Purple to blue gradient hero with floating sparkles.
- Uniform bento grids and identical cards for every section.
- Glassmorphism everywhere.
- Neon cyberpunk overload, fake terminals, fake metrics, invented logos.
- Removing charts or the map to look minimal.
