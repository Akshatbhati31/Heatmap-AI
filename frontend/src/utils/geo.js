export function geometryRings(geometry) {
  if (!geometry || !Array.isArray(geometry.coordinates)) return []

  if (geometry.type === 'Polygon') {
    return geometry.coordinates[0] ? [geometry.coordinates[0]] : []
  }

  if (geometry.type === 'MultiPolygon') {
    return geometry.coordinates
      .map((polygon) => (Array.isArray(polygon) ? polygon[0] : null))
      .filter(Boolean)
  }

  return []
}

export function ringToLatLngs(ring) {
  return (ring ?? []).map(([lng, lat]) => [lat, lng])
}

export function zoneLatLngs(zone) {
  return geometryRings(zone.geometry).map(ringToLatLngs)
}

export function zoneCentroid(zone) {
  const rings = geometryRings(zone.geometry)
  const points = rings.flat()
  if (!points.length) return null

  const sum = points.reduce(
    (acc, [lng, lat]) => ({ lng: acc.lng + lng, lat: acc.lat + lat }),
    { lng: 0, lat: 0 },
  )

  return [sum.lat / points.length, sum.lng / points.length]
}

export function boundsOfZones(zones) {
  const points = zones.flatMap((zone) => geometryRings(zone.geometry).flat())
  if (!points.length) return null

  const lats = points.map((point) => point[1])
  const lngs = points.map((point) => point[0])
  return [
    [Math.min(...lats), Math.min(...lngs)],
    [Math.max(...lats), Math.max(...lngs)],
  ]
}
