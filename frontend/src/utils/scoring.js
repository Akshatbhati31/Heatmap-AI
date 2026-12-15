// Decomposes a zone's priority score into per-metric contributions using the
// scoring_config returned by the ML & AI API (weights + normalisation). This
// mirrors the published formula; it does not create new numbers. When the
// config is missing or incomplete, it returns null and the UI hides the view.

export const METRIC_KEYS = ['land_surface_temp_c', 'ndvi', 'ndbi', 'vegetation_pct', 'built_up_pct']

export const METRIC_SHORT = {
  land_surface_temp_c: 'LST',
  ndvi: 'NDVI',
  ndbi: 'NDBI',
  vegetation_pct: 'Vegetation',
  built_up_pct: 'Built-up',
}

export function normalise(value, range) {
  if (!range || !Number.isFinite(Number(value))) return null
  const { min, max, direction } = range
  if (!(max > min)) return null
  let t = (Number(value) - min) / (max - min)
  t = Math.min(1, Math.max(0, t))
  return direction === 'lower_is_hotter' ? 1 - t : t
}

export function scoreContributions(zone, config) {
  const weights = config?.weights
  const ranges = config?.normalization
  if (!zone?.metrics || !weights || !ranges) return null
  const parts = []
  for (const key of METRIC_KEYS) {
    const weight = Number(weights[key])
    const n = normalise(zone.metrics[key], ranges[key])
    if (!Number.isFinite(weight) || n === null) return null
    parts.push({ key, label: METRIC_SHORT[key], weight, normalised: n, points: n * weight * 100 })
  }
  const total = parts.reduce((sum, part) => sum + part.points, 0)
  return {
    parts,
    total,
    // Flags a mismatch with the API score (e.g. a future model replaces the rules).
    matchesApi: Math.abs(Math.round(total) - Number(zone.priority_score)) <= 1,
  }
}
