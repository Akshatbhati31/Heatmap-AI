# Third-party notices

## zanwei/glass-icon-reveal (logo reveal engine)

Source: https://github.com/zanwei/glass-icon-reveal — `index.html`, adapted into
`src/components/brand/glassRevealEngine.js` (editor UI, presets, uploads, export
and localStorage removed; texture size reduced; dispose/cleanup added).

Licence verified against the upstream `LICENSE` file on 2026-12-15:

```
MIT License

Copyright (c) 2026 Zanwei Guo

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Other adaptations recorded in source headers

These were recorded by the earlier implementation and are noted here per the
headers in the files. They were not re-fetched during the Liquid Glass
refinement (2026-12-15):

- `src/components/ui/LiquidGlass.jsx` — header credits "Apple Tahoe Liquid
  Glass Button" by jahed / Moderato on 21st.dev
  (https://21st.dev/@jahed/components/apple-tahoe-liquid-glass-button), with
  the rim-displacement technique kept and the implementation changed
  (analytic rounded-rect SDF, CSS inset-shadow rim light, Survey Plate
  tokens). The requested 21st component by designali-in
  (https://21st.dev/@designali-in/components/liquid-glass-button, component
  3166) was attempted once on 2026-12-15 and refused by 21st's free-plan
  retrieval limit (`retrieval_limit_reached`, resets 2026-12-16); no code was
  retrieved, purchased or copied from it.
- `src/components/common/Reveal.jsx` — header credits Magic UI "blur-fade"
  (MIT), motion library swapped.
- `src/components/ui/Segmented.jsx` — header credits Cult UI
  "halo-segmented" (MIT), primitives dropped.
