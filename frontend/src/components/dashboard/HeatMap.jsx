import { useEffect, useRef, useState } from 'react'
import { useReducedMotion } from 'framer-motion'
import { Flame, Maximize2, Sprout } from 'lucide-react'
import {
  Circle,
  CircleMarker,
  MapContainer,
  Polygon,
  TileLayer,
  Tooltip,
  ZoomControl,
  useMap,
} from 'react-leaflet'
import {
  boundsOfZones,
  zoneCentroid,
  zoneLatLngs,
} from '../../utils/geo'
import { formatIndex, formatPercent, formatTemp, shortZoneName } from '../../utils/format'
import { getPriorityMeta } from '../../utils/priority'
import { cn } from '../../utils/cn'

function MapController({ zones, selectedId, fitKey }) {
  const map = useMap()
  const reduceMotion = useReducedMotion()
  const previousSelected = useRef(selectedId)
  const previousFit = useRef(fitKey)
  const previousSignature = useRef('')
  const mounted = useRef(false)

  useEffect(() => {
    const bounds = boundsOfZones(zones)
    if (!bounds) return

    const signature = zones.map((zone) => zone.id).join('|')
    const shouldFit =
      !mounted.current ||
      fitKey !== previousFit.current ||
      signature !== previousSignature.current

    if (shouldFit) {
      map.fitBounds(bounds, { padding: [28, 28], maxZoom: 15 })
    } else if (selectedId !== previousSelected.current) {
      const zone = zones.find((item) => item.id === selectedId)
      const centroid = zone ? zoneCentroid(zone) : null
      if (centroid) {
        map.flyTo(centroid, Math.max(map.getZoom(), 14), {
          duration: reduceMotion ? 0 : 0.8,
        })
      }
    }

    previousSelected.current = selectedId
    previousFit.current = fitKey
    previousSignature.current = signature
    mounted.current = true
  }, [zones, selectedId, fitKey, map, reduceMotion])

  useEffect(() => {
    const timeout = window.setTimeout(() => map.invalidateSize(), 180)
    return () => window.clearTimeout(timeout)
  }, [map])

  return null
}

function ZoneTooltip({ zone }) {
  return (
    <div className="min-w-[150px]">
      <p className="font-display text-[12px] font-semibold text-white">
        {shortZoneName(zone.name)}
      </p>
      <div className="mt-1.5 grid grid-cols-[auto_auto] gap-x-4 gap-y-1 font-mono text-[9px]">
        <span className="text-slate-500">LST</span>
        <span className="text-right text-thermal-300">{formatTemp(zone.metrics.land_surface_temp_c)}</span>
        <span className="text-slate-500">NDVI</span>
        <span className="text-right text-emerald-300">{formatIndex(zone.metrics.ndvi)}</span>
        <span className="text-slate-500">Built-up</span>
        <span className="text-right text-frost-300">{formatPercent(zone.metrics.built_up_pct)}</span>
        <span className="text-slate-500">Priority</span>
        <span className="text-right text-slate-300">{zone.priority_score} / 100</span>
      </div>
      <p className="mt-1.5 font-mono text-[8px] uppercase tracking-[0.1em] text-slate-600">
        Click to inspect
      </p>
    </div>
  )
}

export default function HeatMap({ zones, selectedId, onSelect }) {
  const [showHeat, setShowHeat] = useState(true)
  const [showInterventions, setShowInterventions] = useState(true)
  const [fitKey, setFitKey] = useState(0)

  const selectedZone = zones.find((zone) => zone.id === selectedId)
  const initialCenter = (selectedZone && zoneCentroid(selectedZone)) || [28.6139, 77.209]

  return (
    <div className="map-shell relative h-[520px] w-full lg:h-[590px]">
      <MapContainer
        center={initialCenter}
        zoom={13}
        scrollWheelZoom
        zoomControl={false}
        className="h-full w-full"
        aria-label="Interactive urban heat map of synthetic demo zones"
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          subdomains="abc"
          maxZoom={19}
          className="map-tiles-dark"
        />
        <ZoomControl position="bottomright" />
        <MapController zones={zones} selectedId={selectedId} fitKey={fitKey} />

        {showHeat &&
          zones.map((zone) => {
            const center = zoneCentroid(zone)
            const meta = getPriorityMeta(zone.priority_level)
            if (!center) return null
            return (
              <Circle
                key={`heat-${zone.id}`}
                center={center}
                radius={480 + zone.priority_score * 7}
                pathOptions={{
                  className: 'heat-glow',
                  stroke: false,
                  fillColor: meta.mapColor,
                  fillOpacity: 0.2 + zone.priority_score / 520,
                }}
                interactive={false}
              />
            )
          })}

        {zones.map((zone) => {
          const selected = zone.id === selectedId
          const meta = getPriorityMeta(zone.priority_level)
          return zoneLatLngs(zone).map((ring, ringIndex) => (
            <Polygon
              key={`${zone.id}-${ringIndex}`}
              positions={ring}
              pathOptions={{
                className: cn('zone-path', selected && 'is-selected'),
                color: selected ? '#e2e8f0' : meta.mapColor,
                weight: selected ? 2.2 : 1.25,
                opacity: selected ? 1 : 0.72,
                fillColor: meta.mapColor,
                fillOpacity: showHeat ? (selected ? 0.4 : 0.24) : 0.025,
              }}
              eventHandlers={{ click: () => onSelect(zone.id) }}
            >
              <Tooltip sticky>
                <ZoneTooltip zone={zone} />
              </Tooltip>
            </Polygon>
          ))
        })}

        {showInterventions &&
          zones
            .filter((zone) => zone.recommendations?.length)
            .map((zone) => {
              const center = zoneCentroid(zone)
              if (!center) return null
              return (
                <CircleMarker
                  key={`marker-${zone.id}`}
                  center={center}
                  radius={6}
                  pathOptions={{
                    className: 'intervention-pin',
                    color: '#052e22',
                    weight: 2,
                    fillColor: '#34d399',
                    fillOpacity: 0.95,
                  }}
                >
                  <Tooltip direction="top" offset={[0, -8]}>
                    <div className="min-w-[150px]">
                      <p className="font-display text-[11px] font-semibold text-emerald-200">
                        {zone.recommendations.length} cooling action
                        {zone.recommendations.length === 1 ? '' : 's'} ranked
                      </p>
                      <p className="mt-1 text-[10px] text-slate-300">
                        {zone.recommendations[0].action}
                      </p>
                      <p className="mt-1 font-mono text-[8px] uppercase tracking-[0.1em] text-slate-600">
                        {shortZoneName(zone.name)}
                      </p>
                    </div>
                  </Tooltip>
                </CircleMarker>
              )
            })}
      </MapContainer>

      <div className="pointer-events-none absolute inset-x-0 top-0 z-[1000] flex items-start justify-between gap-3 p-3">
        <div className="pointer-events-auto rounded-xl border border-white/[0.09] bg-ink-950/85 px-3 py-2 shadow-lg backdrop-blur-xl">
          <div className="flex items-center gap-2">
            <span className="h-1.5 w-1.5 rounded-full bg-frost-300 shadow-[0_0_8px_rgba(34,211,238,.8)]" />
            <p className="font-mono text-[8px] uppercase tracking-[0.16em] text-slate-400">
              Synthetic demo grid
            </p>
          </div>
          <p className="mt-0.5 font-mono text-[8px] text-slate-600">
            {zones.length} polygons · not satellite-observed
          </p>
        </div>

        <div className="pointer-events-auto flex items-center gap-1 rounded-xl border border-white/[0.09] bg-ink-950/85 p-1 shadow-lg backdrop-blur-xl">
          <button
            type="button"
            onClick={() => setShowHeat((value) => !value)}
            aria-pressed={showHeat}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-mono text-[9px] uppercase tracking-[0.1em] transition',
              showHeat
                ? 'bg-thermal-500/15 text-thermal-200'
                : 'text-slate-500 hover:bg-white/[0.04] hover:text-slate-300',
            )}
          >
            <Flame size={12} />
            Thermal
          </button>
          <button
            type="button"
            onClick={() => setShowInterventions((value) => !value)}
            aria-pressed={showInterventions}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 font-mono text-[9px] uppercase tracking-[0.1em] transition',
              showInterventions
                ? 'bg-emerald-400/10 text-emerald-200'
                : 'text-slate-500 hover:bg-white/[0.04] hover:text-slate-300',
            )}
          >
            <Sprout size={12} />
            Actions
          </button>
          <button
            type="button"
            onClick={() => setFitKey((value) => value + 1)}
            className="grid h-7 w-7 place-items-center rounded-lg text-slate-500 transition hover:bg-white/[0.05] hover:text-white"
            aria-label="Fit all zones in view"
            title="Fit all zones"
          >
            <Maximize2 size={12} />
          </button>
        </div>
      </div>

      <div className="pointer-events-none absolute bottom-3 left-3 z-[1000] rounded-xl border border-white/[0.09] bg-ink-950/85 p-3 shadow-lg backdrop-blur-xl">
        <p className="font-mono text-[8px] uppercase tracking-[0.14em] text-slate-500">
          Heat priority
        </p>
        <div className="thermal-bar mt-1.5 h-1.5 w-32 rounded-full" />
        <div className="mt-1 flex justify-between font-mono text-[8px] text-slate-600">
          <span>Low</span>
          <span>Critical</span>
        </div>
        <div className="mt-2 flex items-center gap-1.5 font-mono text-[8px] text-slate-600">
          <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
          Intervention marker
        </div>
      </div>
    </div>
  )
}
