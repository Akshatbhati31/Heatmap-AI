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
import { getActionPriorityMeta, getPriorityMeta } from '../src/utils/priority.js'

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
  assert.equal(getActionPriorityMeta('medium').label, 'Medium priority')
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
