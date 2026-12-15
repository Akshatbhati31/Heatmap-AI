// Shared between the landing UI and the Three.js scene, kept free of three
// so the main bundle does not pull it in.

// Illustrative thermal ramp: luminance rises with heat so hot cells read brightest.
export const THERMAL_STEPS = ['#16303A', '#2E5E5C', '#8C8A40', '#D4892E', '#E9622A', '#FFD3A8']

const clamp01 = (v) => Math.min(1, Math.max(0, v))
export const smoothstep = (a, b, v) => {
  const t = clamp01((v - a) / (b - a))
  return t * t * (3 - 2 * t)
}

/** 0 = daylight (stages 1 and 4), 1 = night instrument (stages 2 and 3). */
export function nightMix(p) {
  return smoothstep(0.1, 0.26, p) * (1 - smoothstep(0.74, 0.9, p))
}
