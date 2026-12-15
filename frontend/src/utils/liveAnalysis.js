// Pure helpers for explicit demo/live analysis requests, provenance
// presentation, map layer binning, request identity, and planner
// namespacing. Absent data stays absent (null / omitted) — never 0.

const DEMO_CITY = 'Demo City'
const LIVE_DEFAULT_CITY = 'Delhi'
const MAX_CITY_LENGTH = 120

export function buildAnalyzeRequest({ mode = 'demo', city } = {}) {
  if (mode !== 'demo' && mode !== 'live') {
    throw new Error(`Unknown analysis mode: ${mode}`)
  }
  const trimmed = typeof city === 'string' ? city.trim() : ''
  if (trimmed.length > MAX_CITY_LENGTH) {
    throw new Error('City name is too long (max 120 characters)')
  }
  if (mode === 'demo') {
    return { city: trimmed || DEMO_CITY, data_mode: 'demo' }
  }
  if (city !== undefined && trimmed === '') {
    throw new Error('Live mode requires a city name')
  }
  const liveCity = trimmed || LIVE_DEFAULT_CITY
  if (liveCity === DEMO_CITY) {
    throw new Error('Live mode requires a real city name, not Demo City')
  }
  return { city: liveCity, data_mode: 'live' }
}

function present(value) {
  return value !== null && value !== undefined && value !== ''
}

export function parseProvenance(analysis) {
  if (!analysis || typeof analysis !== 'object') {
    return { isSynthetic: null, mode: null, rows: [] }
  }
  const zones = Array.isArray(analysis.zones) ? analysis.zones : []
  let isSynthetic = null
  if (zones.length && typeof zones[0]?.is_synthetic === 'boolean') {
    isSynthetic = zones[0].is_synthetic
  } else if (analysis.data_mode === 'demo') {
    isSynthetic = true
  } else if (analysis.data_mode === 'live') {
    isSynthetic = false
  }
  const rows = []
  const sm =
    analysis.scientific_metadata &&
    typeof analysis.scientific_metadata === 'object'
      ? analysis.scientific_metadata
      : null
  if (sm) {
    const push = (label, value) => {
      if (present(value)) rows.push({ label, value: String(value) })
    }
    push('Landsat scene', sm.thermal_scene_id)
    push('Landsat acquisition', sm.thermal_acquisition_date)
    push('Sentinel-2 scene', sm.optical_scene_id)
    push('Sentinel-2 acquisition', sm.optical_acquisition_date)
    if (present(sm.temporal_diff_days)) {
      push('Temporal difference', `${sm.temporal_diff_days} days`)
    }
    if (present(sm.thermal_native_resolution_m)) {
      push('Thermal native resolution', `${sm.thermal_native_resolution_m} m`)
    }
    if (present(sm.processing_resolution_m)) {
      push('Processing grid', `${sm.processing_resolution_m} m`)
    }
    push('S2 processing baseline', sm.s2_processing_baseline)
    push('Science status', sm.science_quality_status)
    const qc = sm.quality_counts
    if (qc && present(qc.both_valid) && present(qc.total_pixels)) {
      push('Valid pixels', `${qc.both_valid} of ${qc.total_pixels}`)
    }
    if (present(sm.zones_excluded)) push('Zones excluded', sm.zones_excluded)
    if (present(sm.zones_returned)) push('Zones returned', sm.zones_returned)
  }
  return { isSynthetic, mode: analysis.data_mode ?? null, rows }
}

export function zoneMetricValue(zone, metric) {
  if (!zone || typeof zone !== 'object') return null
  let value
  switch (metric) {
    case 'priority':
      value = zone.priority_score
      break
    case 'lst':
      value = zone.metrics?.land_surface_temp_c
      break
    case 'ndvi':
      value = zone.metrics?.ndvi
      break
    case 'ndbi':
      value = zone.metrics?.ndbi
      break
    case 'vegetation':
      value = zone.metrics?.vegetation_pct
      break
    case 'builtUp':
      value = zone.metrics?.built_up_pct
      break
    default:
      return null
  }
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

function round1(value) {
  return Math.round(value * 10) / 10
}

export function layerBins(metric, zones, binCount = 5) {
  const values = (Array.isArray(zones) ? zones : [])
    .map((zone) => zoneMetricValue(zone, metric))
    .filter((value) => value !== null)
  if (!values.length) return { metric, min: null, max: null, bins: [] }
  const min = Math.min(...values)
  const max = Math.max(...values)
  if (min === max) {
    return { metric, min, max, bins: [{ min, max, label: String(min) }] }
  }
  const step = (max - min) / binCount
  const bins = []
  for (let i = 0; i < binCount; i += 1) {
    const lo = min + step * i
    const hi = i === binCount - 1 ? max : min + step * (i + 1)
    bins.push({ min: lo, max: hi, label: `${round1(lo)}–${round1(hi)}` })
  }
  return { metric, min, max, bins }
}

export function isStaleIdentity(identity, currentIdentity) {
  return identity !== currentIdentity
}

export function plannerNamespaceKey(analysis) {
  if (!analysis || typeof analysis !== 'object') return 'no-analysis'
  const mode = analysis.data_mode || 'unknown'
  const city = analysis.city || 'unknown'
  const id = analysis.analysis_id || analysis.data_source || 'unknown'
  return `${mode}:${city}:${id}`.toLowerCase()
}
