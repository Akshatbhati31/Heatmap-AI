import test from 'node:test'
import assert from 'node:assert/strict'

import {
  LIMITATIONS,
  PRIORITY_LEVELS,
  SCORING_WEIGHTS,
} from '../src/data/methodology.js'
import {
  boundsOfZones,
  geometryRings,
  ringToLatLngs,
} from '../src/utils/geo.js'
import {
  formatIndex,
  formatPercent,
  formatTemp,
  shortZoneName,
} from '../src/utils/format.js'
import { getActionPriorityMeta, getPriorityMeta, getSeverityMeta } from '../src/utils/priority.js'

const polygon = {
  geometry: {
    type: 'Polygon',
    coordinates: [
      [
        [77.1, 28.6],
        [77.2, 28.6],
        [77.2, 28.7],
        [77.1, 28.7],
        [77.1, 28.6],
      ],
    ],
  },
}

test('formats measurements without inventing values', () => {
  assert.equal(formatTemp(42.26), '42.3°C')
  assert.equal(formatTemp(null), '—')
  assert.equal(formatTemp(undefined), '—')
  assert.equal(formatTemp(''), '—')
  assert.equal(formatIndex(0.084), '0.08')
  assert.equal(formatIndex('not-a-number'), '—')
  assert.equal(formatPercent(31.25, 1), '31.3%')
  assert.equal(formatPercent(null), '—')
  assert.equal(shortZoneName('Sample Zone 01 · North-West'), 'Sample Zone 01')
})

test('priority metadata covers every contract level and falls back safely', () => {
  assert.equal(getPriorityMeta('critical').label, 'Critical')
  assert.equal(getPriorityMeta('high').label, 'High')
  assert.equal(getPriorityMeta('moderate').label, 'Moderate')
  assert.equal(getPriorityMeta('low').label, 'Low')
  assert.equal(getPriorityMeta('unknown').label, 'Low')
  assert.equal(getActionPriorityMeta('medium').label, 'Medium action priority')
})

test('action priority and driver severity never reuse the zone heat ramp', () => {
  for (const level of ['high', 'medium', 'low']) {
    assert.doesNotMatch(getActionPriorityMeta(level).dot, /heat-/)
    assert.doesNotMatch(getActionPriorityMeta(level).text, /heat-/)
  }
  for (const level of ['high', 'moderate', 'low']) {
    assert.doesNotMatch(getSeverityMeta(level).dot, /heat-/)
    assert.doesNotMatch(getSeverityMeta(level).text, /heat-/)
  }
})

test('polygon rings are converted from GeoJSON lng/lat to Leaflet lat/lng', () => {
  const rings = geometryRings(polygon.geometry)
  assert.equal(rings.length, 1)
  assert.equal(rings[0].length, 5)
  assert.deepEqual(ringToLatLngs(rings[0])[0], [28.6, 77.1])
})

test('MultiPolygon geometry returns each outer ring', () => {
  const rings = geometryRings({
    type: 'MultiPolygon',
    coordinates: [polygon.geometry.coordinates, polygon.geometry.coordinates],
  })
  assert.equal(rings.length, 2)
})

test('zone bounds span every coordinate', () => {
  const bounds = boundsOfZones([
    polygon,
    {
      geometry: {
        type: 'Polygon',
        coordinates: [
          [
            [77.0, 28.5],
            [77.05, 28.5],
            [77.05, 28.55],
            [77.0, 28.5],
          ],
        ],
      },
    },
  ])
  assert.deepEqual(bounds, [
    [28.5, 77.0],
    [28.7, 77.2],
  ])
})

test('scoring weights sum to 100 and match the published order', () => {
  assert.equal(
    SCORING_WEIGHTS.reduce((total, item) => total + item.weight, 0),
    100,
  )
  assert.deepEqual(
    SCORING_WEIGHTS.map((item) => item.weight),
    [35, 20, 15, 15, 15],
  )
})

test('priority thresholds match the published screening contract', () => {
  assert.deepEqual(
    PRIORITY_LEVELS.map((item) => [item.level, item.min]),
    [
      ['critical', 75],
      ['high', 60],
      ['moderate', 40],
      ['low', 0],
    ],
  )
})

test('the UI repeats the synthetic-data and LST disclaimers', () => {
  assert.ok(LIMITATIONS.some((line) => line.includes('synthetic')))
  assert.ok(LIMITATIONS.some((line) => line.includes('not air temperature')))
  assert.ok(LIMITATIONS.some((line) => line.includes('not a trained model')))
})

import { normalise, scoreContributions } from '../src/utils/scoring.js'

test('score contributions reproduce the API score from the published config', () => {
  const config = {
    weights: { land_surface_temp_c: 0.35, ndvi: 0.2, ndbi: 0.15, vegetation_pct: 0.15, built_up_pct: 0.15 },
    normalization: {
      land_surface_temp_c: { min: 28, max: 45, direction: 'higher_is_hotter' },
      ndvi: { min: 0, max: 0.6, direction: 'lower_is_hotter' },
      ndbi: { min: -0.2, max: 0.6, direction: 'higher_is_hotter' },
      vegetation_pct: { min: 0, max: 100, direction: 'lower_is_hotter' },
      built_up_pct: { min: 0, max: 100, direction: 'higher_is_hotter' },
    },
  }
  const zone = {
    priority_score: 88,
    metrics: { land_surface_temp_c: 42.3, ndvi: 0.08, ndbi: 0.58, vegetation_pct: 8, built_up_pct: 86 },
  }
  const result = scoreContributions(zone, config)
  assert.equal(result.parts.length, 5)
  assert.equal(Math.round(result.total), 88)
  assert.ok(result.matchesApi)
})

test('score contributions refuse to guess when the config is incomplete', () => {
  assert.equal(scoreContributions({ metrics: {} }, null), null)
  assert.equal(scoreContributions({ metrics: { ndvi: 0.1 } }, { weights: {}, normalization: {} }), null)
  assert.equal(normalise(0.3, { min: 0, max: 0.6, direction: 'lower_is_hotter' }), 0.5)
  assert.equal(normalise(99, { min: 28, max: 45, direction: 'higher_is_hotter' }), 1)
})

import {
  buildAnalyzeRequest,
  parseProvenance,
  layerBins,
  zoneMetricValue,
  isStaleIdentity,
  plannerNamespaceKey,
} from '../src/utils/liveAnalysis.js'

const LIVE_FABRICATED = {
  city: 'Hauz Khas, New Delhi',
  data_mode: 'live',
  data_source: 'USGS/NASA Landsat Collection 2 Level-2 via Microsoft Planetary Computer (X) + ESA Copernicus Sentinel-2 Level-2A via Microsoft Planetary Computer (Y)',
  scientific_metadata: {
    thermal_scene_id: 'LC08_L2SP_147040_20260609_02_T1',
    thermal_acquisition_date: '2026-06-09T05:24:07Z',
    thermal_cloud_cover_pct: 0.0,
    optical_scene_id: 'S2B_MSIL2A_20260607T052639_R105_T43RGM_X',
    optical_acquisition_date: '2026-06-07T05:26:39Z',
    optical_cloud_cover_pct: 0.028,
    temporal_diff_days: 1.998,
    science_quality_status: 'ok',
    warnings: [],
    quality_counts: { total_pixels: 11300, thermal_valid: 11300, optical_valid: 11300, both_valid: 11300 },
    processing_resolution_m: 10,
    thermal_native_resolution_m: 100,
    zones_requested: 4,
    zones_returned: 4,
    zones_excluded: 0,
    s2_processing_baseline: '05.12',
  },
  zones: [
    {
      id: 'zone_001',
      priority_score: 53,
      is_synthetic: false,
      metrics: { land_surface_temp_c: 41.5, ndvi: 0.32, ndbi: -0.1, vegetation_pct: 68.8, built_up_pct: 12.7 },
    },
  ],
}

test('buildAnalyzeRequest defaults to demo and guards live mode', () => {
  assert.deepEqual(buildAnalyzeRequest(), { city: 'Demo City', data_mode: 'demo' })
  assert.deepEqual(buildAnalyzeRequest({ mode: 'live' }), { city: 'Delhi', data_mode: 'live' })
  assert.deepEqual(
    buildAnalyzeRequest({ mode: 'live', city: '  Hauz Khas, New Delhi  ' }),
    { city: 'Hauz Khas, New Delhi', data_mode: 'live' },
  )
  assert.throws(() => buildAnalyzeRequest({ mode: 'live', city: 'Demo City' }))
  assert.throws(() => buildAnalyzeRequest({ mode: 'live', city: '   ' }))
  assert.throws(() => buildAnalyzeRequest({ city: 'x'.repeat(121) }))
  assert.throws(() => buildAnalyzeRequest({ mode: 'real' }))
})

test('parseProvenance derives synthetic state and omits missing fields', () => {
  const live = parseProvenance(LIVE_FABRICATED)
  assert.equal(live.isSynthetic, false)
  const text = live.rows.map((r) => `${r.label}: ${r.value}`).join('\n')
  assert.match(text, /LC08_L2SP_147040_20260609_02_T1/)
  assert.match(text, /S2B_MSIL2A_20260607T052639/)
  assert.match(text, /05\.12/)
  assert.match(text, /100/)
  assert.match(text, /11300/)

  const missing = parseProvenance({
    ...LIVE_FABRICATED,
    scientific_metadata: { thermal_scene_id: 'LC08_ONLY' },
  })
  assert.equal(missing.rows.length, 1)
  assert.equal(missing.rows[0].value, 'LC08_ONLY')

  const demo = parseProvenance({
    data_mode: 'demo',
    scientific_metadata: null,
    zones: [{ id: 'zone_001', is_synthetic: true }],
  })
  assert.equal(demo.isSynthetic, true)
  assert.equal(demo.rows.some((r) => r.label.toLowerCase().includes('landsat')), false)

  const empty = parseProvenance({})
  assert.equal(empty.isSynthetic, null)
  assert.deepEqual(empty.rows, [])
})

test('zoneMetricValue and layerBins derive honest per-layer ranges', () => {
  const zone = LIVE_FABRICATED.zones[0]
  assert.equal(zoneMetricValue(zone, 'priority'), 53)
  assert.equal(zoneMetricValue(zone, 'lst'), 41.5)
  assert.equal(zoneMetricValue(zone, 'ndvi'), 0.32)
  assert.equal(zoneMetricValue(zone, 'ndbi'), -0.1)
  assert.equal(zoneMetricValue(zone, 'vegetation'), 68.8)
  assert.equal(zoneMetricValue(zone, 'builtUp'), 12.7)
  assert.equal(zoneMetricValue({}, 'lst'), null)

  const zones = [40, 45, 50].map((v, i) => ({
    id: `z${i}`,
    metrics: { land_surface_temp_c: v },
  }))
  const bins = layerBins('lst', zones)
  assert.equal(bins.min, 40)
  assert.equal(bins.max, 50)
  assert.equal(bins.bins.length, 5)
  assert.equal(bins.bins[0].min, 40)
  assert.equal(bins.bins[bins.bins.length - 1].max, 50)

  const equal = layerBins('lst', zones.map((z) => ({ ...z, metrics: { land_surface_temp_c: 42 } })))
  assert.equal(equal.bins.length, 1)
  assert.deepEqual(layerBins('lst', [{ id: 'x', metrics: {} }]), { metric: 'lst', min: null, max: null, bins: [] })
})

test('stale identity and planner namespace are context-scoped', () => {
  assert.equal(isStaleIdentity('req-1', 'req-1'), false)
  assert.equal(isStaleIdentity('req-1', 'req-2'), true)

  const demoAnalysis = { city: 'Demo City', data_mode: 'demo', analysis_id: 'a1', zones: [{ id: 'zone_001' }] }
  const keyA = plannerNamespaceKey(demoAnalysis)
  assert.equal(keyA, plannerNamespaceKey(demoAnalysis))
  assert.notEqual(keyA, plannerNamespaceKey(LIVE_FABRICATED))
  assert.equal(typeof plannerNamespaceKey(null), 'string')
})
