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
