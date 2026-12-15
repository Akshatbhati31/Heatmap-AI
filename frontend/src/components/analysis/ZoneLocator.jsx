import { useEffect } from 'react'
import { MapContainer, Polygon, TileLayer, useMap } from 'react-leaflet'
import { boundsOfZones, zoneLatLngs } from '../../utils/geo'
import { getPriorityMeta } from '../../utils/priority'
import { shortZoneName } from '../../utils/format'

function Fit({ zones }) {
  const map = useMap()
  useEffect(() => {
    const timeout = window.setTimeout(() => {
      map.invalidateSize()
      const bounds = boundsOfZones(zones)
      if (bounds) map.fitBounds(bounds, { padding: [20, 20], animate: false })
    }, 120)
    return () => window.clearTimeout(timeout)
  }, [map, zones])
  return null
}

/** Static locator: where this zone sits among the others. Not interactive. */
export default function ZoneLocator({ zones, zoneId }) {
  const zone = zones.find((item) => item.id === zoneId)
  return (
    <figure className="min-w-0">
      <div className="map-shell aspect-[4/3] w-full rounded-[14px] border border-line-soft" data-lenis-prevent>
        <MapContainer
          center={[28.6139, 77.209]}
          zoom={13}
          zoomSnap={0.25}
          zoomDelta={0.5}
          zoomControl={false}
          dragging={false}
          scrollWheelZoom={false}
          doubleClickZoom={false}
          touchZoom={false}
          boxZoom={false}
          keyboard={false}
          attributionControl
          className="h-full w-full"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            subdomains="abc"
            className="map-tiles"
          />
          <Fit zones={zones} />
          {zones.map((item) => {
            const active = item.id === zoneId
            const meta = getPriorityMeta(item.priority_level)
            return zoneLatLngs(item).map((ring, index) => (
              <Polygon
                key={`${item.id}-${index}`}
                positions={ring}
                interactive={false}
                pathOptions={{
                  color: active ? '#11181B' : meta.mapColor,
                  weight: active ? 3 : 1,
                  fillColor: meta.mapColor,
                  fillOpacity: active ? 0.7 : 0.16,
                }}
              />
            ))
          })}
        </MapContainer>
      </div>
      <figcaption className="mt-2 text-xs text-ink-3">
        {zone ? `${shortZoneName(zone.name)} outlined among ${zones.length} demo zones.` : ''} Synthetic geometry.
      </figcaption>
    </figure>
  )
}
