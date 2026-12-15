import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatIndex, formatPercent, formatTemp, shortZoneName } from '../../utils/format'
import { getPriorityMeta } from '../../utils/priority'

const AXIS = { fill: '#56636A', fontSize: 11, fontFamily: 'IBM Plex Mono, monospace' }
const GRID = '#DAE0DE'

function chartLabel(name = '') {
  return shortZoneName(name).replace('Sample Zone ', 'Zone ')
}

function ChartTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const item = payload[0]?.payload
  if (!item) return null
  const meta = getPriorityMeta(item.priority_level)
  return (
    <div className="rounded-[10px] border border-line bg-paper px-3 py-2.5 shadow-float">
      <p className="text-[13px] font-semibold text-ink">{item.fullName}</p>
      <p className={`mt-0.5 text-xs font-medium ${meta.text}`}>
        {meta.label} · {item.score} / 100
      </p>
      <dl className="num mt-2 grid grid-cols-[auto_auto] gap-x-5 gap-y-0.5 text-xs text-ink">
        <dt className="text-ink-3">LST</dt>
        <dd className="text-right">{formatTemp(item.lst)}</dd>
        <dt className="text-ink-3">NDVI</dt>
        <dd className="text-right">{formatIndex(item.ndvi)}</dd>
        <dt className="text-ink-3">Vegetation</dt>
        <dd className="text-right">{formatPercent(item.vegetation_pct, 1)}</dd>
      </dl>
    </div>
  )
}

function ScatterDot({ cx, cy, payload }) {
  if (!Number.isFinite(cx) || !Number.isFinite(cy)) return null
  return (
    <g>
      <circle cx={cx} cy={cy} r={8} fill={payload.fill} stroke="#F6F7F6" strokeWidth={2} />
      <text x={cx + 12} y={cy + 4} fontSize={11} fontFamily="IBM Plex Mono, monospace" fill="#384347">
        {payload.short}
      </text>
    </g>
  )
}

function ChartFrame({ title, note, children, footer, summary }) {
  return (
    <figure className="plate flex min-w-0 flex-col p-5">
      <figcaption>
        <h3 className="text-base font-semibold text-ink">{title}</h3>
        <p className="mt-1 text-sm text-ink-3">{note}</p>
      </figcaption>
      <div className="mt-4 h-[280px] w-full" role="img" aria-label={summary}>
        {/* The summary above is the accessible text; the SVG itself is hidden from assistive tech. */}
        <div className="h-full w-full" aria-hidden="true">{children}</div>
      </div>
      {footer && <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-xs text-ink-3">{footer}</div>}
    </figure>
  )
}

export default function DashboardCharts({ zones, averageLst }) {

  const rows = zones.map((zone) => ({
    id: zone.id,
    name: chartLabel(zone.name),
    short: chartLabel(zone.name).replace('Zone ', 'Z'),
    fullName: zone.name,
    lst: zone.metrics.land_surface_temp_c,
    ndvi: zone.metrics.ndvi,
    vegetation_pct: zone.metrics.vegetation_pct,
    score: zone.priority_score,
    priority_level: zone.priority_level,
    fill: getPriorityMeta(zone.priority_level).mapColor,
  }))
  const barData = [...rows].sort((a, b) => b.lst - a.lst)
  const scatterData = rows.map((row) => ({ ...row, x: row.ndvi, y: row.lst }))

  const barSummary = `Bar chart of land-surface temperature by zone. ${barData
    .map((row) => `${row.name} ${formatTemp(row.lst)}`)
    .join(', ')}. Mean ${formatTemp(averageLst)}.`
  const scatterSummary = `Scatter of NDVI against land-surface temperature. ${scatterData
    .map((row) => `${row.name}: NDVI ${formatIndex(row.ndvi)}, ${formatTemp(row.lst)}`)
    .join('; ')}.`

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <ChartFrame
        title="Surface temperature by zone"
        note="Hottest first, coloured by priority band. Dashed line is the city mean; the axis starts at 28 °C."
        summary={barSummary}
        footer={<span>Land-surface temperature, synthetic demo values. Not air temperature.</span>}
      >
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={barData} margin={{ top: 18, right: 8, left: -12, bottom: 0 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="name" tick={AXIS} axisLine={{ stroke: '#C9D0CE' }} tickLine={false} interval={0} height={30} />
            <YAxis domain={[28, 45]} ticks={[28, 32, 36, 40, 44]} tick={AXIS} axisLine={false} tickLine={false} unit="°" width={44} />
            <Tooltip content={<ChartTooltip />} cursor={{ fill: 'rgba(17,24,27,0.04)' }} />
            <ReferenceLine
              y={averageLst}
              stroke="#11181B"
              strokeDasharray="4 4"
              label={{ value: `mean ${formatTemp(averageLst)}`, fill: '#11181B', fontSize: 11, position: 'insideTopRight', fontFamily: 'IBM Plex Mono, monospace' }}
            />
            <Bar dataKey="lst" radius={[3, 3, 0, 0]} maxBarSize={44} isAnimationActive={false}>
              {barData.map((entry) => (
                <Cell key={entry.id} fill={entry.fill} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </ChartFrame>

      <ChartFrame
        title="Vegetation against surface heat"
        note="Each point is a zone. Dashed lines mark the screening thresholds."
        summary={scatterSummary}
        footer={
          <>
            <span>NDVI below 0.30 flags a vegetation driver (below 0.20 is rated high severity)</span>
            <span>LST at or above 40°C: high-heat threshold</span>
          </>
        }
      >
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 18, right: 28, left: -12, bottom: 8 }}>
            <CartesianGrid stroke={GRID} />
            <XAxis
              type="number"
              dataKey="x"
              name="NDVI"
              domain={[0, 0.6]}
              ticks={[0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6]}
              tick={AXIS}
              axisLine={{ stroke: '#C9D0CE' }}
              tickLine={false}
              tickFormatter={(value) => value.toFixed(1)}
              label={{ value: 'NDVI', position: 'insideBottomRight', offset: -4, fill: '#56636A', fontSize: 11 }}
            />
            <YAxis type="number" dataKey="y" name="LST" domain={[28, 45]} ticks={[28, 32, 36, 40, 44]} tick={AXIS} axisLine={false} tickLine={false} tickFormatter={(v) => `${v}°`} width={44} />
            <Tooltip content={<ChartTooltip />} cursor={{ strokeDasharray: '3 3', stroke: '#8A9497' }} />
            <ReferenceLine x={0.3} stroke="#3E7247" strokeDasharray="4 4" />
            <ReferenceLine y={40} stroke="#B42E1C" strokeDasharray="4 4" />
            <Scatter data={scatterData} isAnimationActive={false} shape={<ScatterDot />} />
          </ScatterChart>
        </ResponsiveContainer>
      </ChartFrame>
    </div>
  )
}
