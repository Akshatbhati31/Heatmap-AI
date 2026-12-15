import { useEffect, useRef, useState } from 'react'
import { useReducedMotion } from 'framer-motion'
import { ArrowRight, Flame, Maximize2, Minus, Plus, Sprout } from 'lucide-react'
import L from 'leaflet'
import { CircleMarker, MapContainer, Marker, Polygon, TileLayer, Tooltip, useMap } from 'react-leaflet'
import { Link } from 'react-router-dom'
import LiquidGlass, { GLASS } from '../ui/LiquidGlass'
import { boundsOfZones, zoneCentroid, zoneLatLngs } from '../../utils/geo'
import { formatIndex, formatPercent, formatTemp, shortZoneName } from '../../utils/format'
import { getPriorityMeta, PRIORITY_ORDER } from '../../utils/priority'
import { layerBins, zoneMetricValue } from '../../utils/liveAnalysis'
import Segmented from '../ui/Segmented'
import { cn } from '../../utils/cn'

const BANDS = { critical: '75–100', high: '60–74', moderate: '40–59', low: '0–39' }
const LAYER_LABELS = { priority: 'Priority', lst: 'LST', ndvi: 'NDVI', ndbi: 'NDBI', vegetation: 'Vegetation', builtUp: 'Built-up' }
const LAYER_FILLS = ['#D8E4EA', '#A9C6D4', '#6F9FB8', '#3F7D9B', '#1F5C7A']

// Keep zones clear of the floating glass: the inspector (top left, sm and up) and the layer toggles.
function fitPadding(map) {
  const wide = map.getContainer().clientWidth >= 640
  return wide
    ? { paddingTopLeft: [304, 28], paddingBottomRight: [64, 28] }
    : { paddingTopLeft: [20, 20], paddingBottomRight: [56, 64] }
}

function MapController({ zones, selectedId, fitKey, onReady }) {
  const map = useMap()
  const reduceMotion = useReducedMotion()
  const previousSelected = useRef(selectedId)
  const previousFit = useRef(fitKey)
  const previousSignature = useRef('')
  const mounted = useRef(false)

  useEffect(() => {
    onReady?.(map)
  }, [map, onReady])

  useEffect(() => {
    const bounds = boundsOfZones(zones)
    if (!bounds) return
    const signature = zones.map((zone) => zone.id).join('|')
    const shouldFit = !mounted.current || fitKey !== previousFit.current || signature !== previousSignature.current

    if (shouldFit) {
      map.fitBounds(bounds, { ...fitPadding(map), maxZoom: 16 })
    } else if (selectedId !== previousSelected.current) {
      const zone = zones.find((item) => item.id === selectedId)
      const centroid = zone ? zoneCentroid(zone) : null
      if (centroid && !map.getBounds().pad(-0.2).contains(centroid)) {
        map.panTo(centroid, { animate: !reduceMotion, duration: 0.6 })
      }
    }
    previousSelected.current = selectedId
    previousFit.current = fitKey
    previousSignature.current = signature
    mounted.current = true
  }, [zones, selectedId, fitKey, map, reduceMotion])

  // The container can still be settling (lazy chunk, fonts) when the first
  // fit runs, so refit once its size is final.
  useEffect(() => {
    const timeout = window.setTimeout(() => {
      map.invalidateSize()
      const bounds = boundsOfZones(zones)
      if (bounds) map.fitBounds(bounds, { ...fitPadding(map), maxZoom: 16, animate: false })
    }, 200)
    return () => window.clearTimeout(timeout)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map])

  return null
}

function ZoneTooltip({ zone }) {
  const meta = getPriorityMeta(zone.priority_level)
  return (
    <div className="min-w-[180px] text-ink">
      <p className="text-[13px] font-semibold">{shortZoneName(zone.name)}</p>
      <p className={cn('mt-0.5 text-xs font-medium', meta.text)}>
        {meta.label} · {zone.priority_score} / 100
      </p>
      <dl className="num mt-2 grid grid-cols-[auto_auto] gap-x-5 gap-y-0.5 text-xs">
        <dt className="text-ink-3">LST</dt>
        <dd className="text-right">{formatTemp(zone.metrics.land_surface_temp_c)}</dd>
        <dt className="text-ink-3">NDVI</dt>
        <dd className="text-right">{formatIndex(zone.metrics.ndvi)}</dd>
        <dt className="text-ink-3">Built-up</dt>
        <dd className="text-right">{formatPercent(zone.metrics.built_up_pct)}</dd>
      </dl>
    </div>
  )
}

function ToggleChip({ pressed, onClick, icon: Icon, children }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={pressed}
      className={cn(
        'inline-flex min-h-[36px] items-center gap-1.5 rounded-full px-3 text-[13px] font-medium transition-colors',
        pressed ? 'bg-ink text-paper' : 'text-ink-3 ring-1 ring-inset ring-ink/25 hover:bg-white/60 hover:text-ink',
      )}
    >
      <Icon size={14} aria-hidden="true" />
      {children}
    </button>
  )
}

export default function HeatMap({ zones, selectedId, onSelect, height = 'h-[440px] sm:h-[560px] lg:h-[640px]' }) {
  const [showHeat, setShowHeat] = useState(true)
  const [layer, setLayer] = useState('priority')
  const [showActions, setShowActions] = useState(true)
  const [fitKey, setFitKey] = useState(0)
  const [map, setMap] = useState(null)

  const selectedZone = zones.find((zone) => zone.id === selectedId)
  const initialCenter = (selectedZone && zoneCentroid(selectedZone)) || [28.6139, 77.209]
  const mapBins = layerBins(layer, zones)
  const isSynthetic = zones[0]?.is_synthetic !== false
  const fillFor = (zone, meta) => {
    if (layer === 'priority') return meta.mapColor
    const value = zoneMetricValue(zone, layer)
    if (value == null || !mapBins.bins.length) return '#E5E7E6'
    let idx = mapBins.bins.findIndex((bin) => value >= bin.min && value <= bin.max)
    if (idx < 0) idx = value < mapBins.min ? 0 : mapBins.bins.length - 1
    return LAYER_FILLS[Math.min(idx, LAYER_FILLS.length - 1)]
  }

  return (
    <div>
    <div className={cn('map-shell relative w-full rounded-[14px] border border-line-soft', height)} data-lenis-prevent>
      <MapContainer
        center={initialCenter}
        zoom={13}
          zoomSnap={0.25}
          zoomDelta={0.5}
        scrollWheelZoom
        zoomControl={false}
        className="h-full w-full"
        aria-label={isSynthetic ? 'Map of synthetic demo zones coloured by heat priority' : `Map of satellite-observed zones coloured by ${LAYER_LABELS[layer]}`}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          subdomains="abc"
          maxZoom={19}
          className="map-tiles"
        />
        <MapController zones={zones} selectedId={selectedId} fitKey={fitKey} onReady={setMap} />

        {zones.map((zone) => {
          const selected = zone.id === selectedId
          const meta = getPriorityMeta(zone.priority_level)
          const fill = fillFor(zone, meta)
          return zoneLatLngs(zone).map((ring, ringIndex) => (
            <Polygon
              key={`${zone.id}-${ringIndex}`}
              positions={ring}
              pathOptions={{
                className: 'zone-path',
                color: selected ? '#11181B' : fill,
                weight: selected ? 3 : 1.5,
                opacity: 1,
                fillColor: fill,
                fillOpacity: showHeat ? (selected ? 0.62 : 0.46) : 0.06,
              }}
              eventHandlers={{ click: () => onSelect(zone.id) }}
            >
              <Tooltip sticky>
                <ZoneTooltip zone={zone} />
              </Tooltip>
            </Polygon>
          ))
        })}

        {zones.map((zone) => {
          const center = zoneCentroid(zone)
          if (!center) return null
          const selected = zone.id === selectedId
          return (
            <Marker
              key={`label-${zone.id}`}
              position={center}
              interactive={false}
              keyboard={false}
              icon={L.divIcon({
                className: 'zone-score',
                html: `<span class="${selected ? 'is-selected' : ''}">${zone.priority_score}</span>`,
                iconSize: [44, 26],
                iconAnchor: [22, 22],
              })}
            />
          )
        })}

        {showActions &&
          zones
            .filter((zone) => zone.recommendations?.length)
            .map((zone) => {
              const center = zoneCentroid(zone)
              if (!center) return null
              const offset = [center[0] - 0.0032, center[1]]
              return (
                <CircleMarker
                  key={`actions-${zone.id}`}
                  center={offset}
                  radius={7}
                  pathOptions={{ color: '#F6F7F6', weight: 2, fillColor: '#0F6E62', fillOpacity: 1 }}
                  eventHandlers={{ click: () => onSelect(zone.id) }}
                >
                  <Tooltip direction="top" offset={[0, -8]}>
                    <div className="min-w-[170px] text-ink">
                      <p className="text-[13px] font-semibold">
                        {zone.recommendations.length} candidate action{zone.recommendations.length === 1 ? '' : 's'}
                      </p>
                      <p className="mt-0.5 text-xs text-ink-2">First: {zone.recommendations[0].action}</p>
                      <p className="mt-1 text-xs text-ink-3">{shortZoneName(zone.name)}</p>
                    </div>
                  </Tooltip>
                </CircleMarker>
              )
            })}
      </MapContainer>

      <div className="pointer-events-none absolute inset-x-0 top-0 z-[1000] hidden flex-wrap items-start justify-between gap-2 p-3 sm:flex">
        <LiquidGlass {...GLASS.panel} className="pointer-events-auto w-[272px] px-4 py-3" aria-live="polite">
          {selectedZone ? (
            <>
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs text-ink-3">Selected zone</p>
                  <p className="truncate text-[15px] font-semibold text-ink">{shortZoneName(selectedZone.name)}</p>
                </div>
                <p className="num text-right text-2xl font-medium leading-none text-ink">
                  {selectedZone.priority_score}
                  <span className="block text-2xs font-normal text-ink-3">/100</span>
                </p>
              </div>
              <p className={cn('mt-1 text-xs font-medium', getPriorityMeta(selectedZone.priority_level).text)}>
                {getPriorityMeta(selectedZone.priority_level).label} priority
                <span className="num font-normal text-ink-2"> · LST {formatTemp(selectedZone.metrics.land_surface_temp_c)}</span>
              </p>
              <Link
                to={`/analysis/${selectedZone.id}`}
                className="mt-2 inline-flex min-h-[32px] items-center gap-1 text-[13px] font-medium text-ink underline-offset-4 hover:underline"
              >
                Open zone report
                <ArrowRight size={14} aria-hidden="true" />
              </Link>
            </>
          ) : (
            <p className="text-[13px] text-ink-2">Select a zone to inspect it.</p>
          )}
          <p className="mt-2 border-t border-ink/10 pt-2 text-2xs text-ink-3">
            {isSynthetic ? `Synthetic demo grid · ${zones.length} zones, not satellite-observed` : `Satellite-observed zones · ${zones.length} zones — zone aggregates, not raster pixels`}
          </p>
        </LiquidGlass>
      </div>

      {/* Layer toggles: top right on larger screens, bottom left on phones so zones stay clear. */}
      <div className="pointer-events-none absolute bottom-3 left-3 z-[1000] flex flex-col items-end gap-2 sm:bottom-auto sm:left-auto sm:right-3 sm:top-3">
          <LiquidGlass className="pointer-events-auto p-1">
            <Segmented
              ariaLabel="Map layer"
              items={Object.entries(LAYER_LABELS).map(([value, label]) => ({ value, label }))}
              value={layer}
              onValueChange={setLayer}
            />
          </LiquidGlass>
        <LiquidGlass {...GLASS.control} className="pointer-events-auto flex items-center gap-1 p-1" role="toolbar" aria-label="Map layers">
          <ToggleChip pressed={showHeat} onClick={() => setShowHeat((v) => !v)} icon={Flame}>{layer === 'priority' ? 'Priority fill' : `${LAYER_LABELS[layer]} fill`}</ToggleChip>
          <ToggleChip pressed={showActions} onClick={() => setShowActions((v) => !v)} icon={Sprout}>Actions</ToggleChip>
        </LiquidGlass>
      </div>

      <div className="pointer-events-none absolute bottom-3 right-3 z-[1000] flex flex-col items-end gap-2">
        <LiquidGlass {...GLASS.control} radius={22} className="pointer-events-auto flex flex-col p-1">
          <button type="button" onClick={() => map?.zoomIn()} className="grid h-9 w-9 place-items-center rounded-full text-ink hover:bg-white/60" aria-label="Zoom in">
            <Plus size={16} aria-hidden="true" />
          </button>
          <button type="button" onClick={() => map?.zoomOut()} className="grid h-9 w-9 place-items-center rounded-full text-ink hover:bg-white/60" aria-label="Zoom out">
            <Minus size={16} aria-hidden="true" />
          </button>
          <span className="mx-2 h-px bg-ink/10" aria-hidden="true" />
          <button type="button" onClick={() => setFitKey((v) => v + 1)} className="grid h-9 w-9 place-items-center rounded-full text-ink hover:bg-white/60" aria-label="Fit all zones in view" title="Fit all zones">
            <Maximize2 size={15} aria-hidden="true" />
          </button>
        </LiquidGlass>
      </div>

      <div className="pointer-events-none absolute bottom-3 left-3 z-[1000] hidden rounded-[12px] sm:block border border-line-soft bg-paper/95 px-3.5 py-3 shadow-float">
        <p className="text-xs font-medium text-ink">{layer === 'priority' ? 'Heat priority score' : LAYER_LABELS[layer]}</p>
        <ul className="mt-2 space-y-1">
          {layer === 'priority'
            ? PRIORITY_ORDER.map((level) => {
                const meta = getPriorityMeta(level)
                return (
                  <li key={level} className="flex items-center gap-2 text-xs text-ink-2">
                    <span className="h-3 w-4 rounded-[2px]" style={{ background: meta.mapColor }} aria-hidden="true" />
                    <span className="w-16">{meta.label}</span>
                    <span className="num text-ink-3">{BANDS[level]}</span>
                  </li>
                )
              })
            : mapBins.bins.map((bin, index) => (
                <li key={bin.label} className="flex items-center gap-2 text-xs text-ink-2">
                  <span className="h-3 w-4 rounded-[2px]" style={{ background: LAYER_FILLS[index] }} aria-hidden="true" />
                  <span className="num text-ink-3">{bin.label}</span>
                </li>
              ))}
          <li className="flex items-center gap-2 pt-1 text-xs text-ink-2">
            <span className="grid h-3 w-4 place-items-center" aria-hidden="true">
              <span className="h-2.5 w-2.5 rounded-full border-2 border-paper bg-cool ring-1 ring-cool" />
            </span>
            Candidate actions
          </li>
        </ul>
      </div>
    </div>
      <p className="mt-2 px-1 text-xs text-ink-3 sm:hidden">
        {isSynthetic ? `Synthetic demo grid · ${zones.length} zones, not satellite-observed` : `Satellite-observed zones · ${zones.length} zones — zone aggregates, not raster pixels`}
      </p>
      <ul className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 px-1 text-xs text-ink-2 sm:hidden" aria-label="Map legend">
        {layer === 'priority'
          ? PRIORITY_ORDER.map((level) => (
              <li key={level} className="flex items-center gap-1.5">
                <span className="h-2.5 w-3 rounded-[2px]" style={{ background: getPriorityMeta(level).mapColor }} aria-hidden="true" />
                {getPriorityMeta(level).label} <span className="num text-ink-3">{BANDS[level]}</span>
              </li>
            ))
          : mapBins.bins.map((bin, index) => (
              <li key={bin.label} className="flex items-center gap-1.5">
                <span className="h-2.5 w-3 rounded-[2px]" style={{ background: LAYER_FILLS[index] }} aria-hidden="true" />
                <span className="num text-ink-3">{bin.label}</span>
              </li>
            ))}
        <li className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-full bg-cool" aria-hidden="true" />
          Candidate actions
        </li>
      </ul>
    </div>
  )
}
