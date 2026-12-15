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
import { BarChart3, CircleDot } from 'lucide-react'
import { useReducedMotion } from 'framer-motion'
import GlassCard from '../ui/GlassCard'
import { formatIndex, formatPercent, formatTemp } from '../../utils/format'
import { getPriorityMeta } from '../../utils/priority'

function chartLabel(name = '') {
  return name.split('·')[0].replace('Sample Zone ', 'Zone ').trim()
}

function ScatterDot({ cx, cy, payload }) {
  if (!Number.isFinite(cx) || !Number.isFinite(cy)) return null
  return (
    <circle
      cx={cx}
      cy={cy}
      r={6.5}
      fill={payload.fill}
      fillOpacity={0.9}
      stroke={payload.fill}
      strokeWidth={1.2}
    >
      <title>
        {`${payload.fullName}: NDVI ${formatIndex(payload.ndvi)}, land-surface temperature ${formatTemp(payload.lst)}, priority ${payload.score} of 100`}
      </title>
    </circle>
  )
}

function ChartTooltip({ active, payload }) {
  if (!active || !payload?.length) return null
  const item = payload[0]?.payload
  if (!item) return null
  const meta = getPriorityMeta(item.priority_level)

  return (
    <div className="rounded-xl border border-white/10 bg-ink-950/95 p-3 shadow-2xl backdrop-blur-xl">
      <div className="flex items-center gap-2">
        <span className={`h-1.5 w-1.5 rounded-full ${meta.dot}`} />
        <p className="font-display text-[11px] font-semibold text-slate-100">{item.name}</p>
      </div>
      <div className="mt-2 grid grid-cols-[auto_auto] gap-x-4 gap-y-1 font-mono text-[9px]">
        <span className="text-slate-500">LST</span>
        <span className="text-right text-thermal-300">{formatTemp(item.lst)}</span>
        <span className="text-slate-500">NDVI</span>
        <span className="text-right text-emerald-300">{formatIndex(item.ndvi)}</span>
        <span className="text-slate-500">Vegetation</span>
        <span className="text-right text-slate-300">{formatPercent(item.vegetation_pct)}</span>
        <span className="text-slate-500">Priority</span>
        <span className="text-right text-slate-300">
          {item.score} · {meta.label.toLowerCase()}
        </span>
      </div>
    </div>
  )
}

export default function DashboardCharts({ zones, averageLst }) {
  const reduceMotion = useReducedMotion()

  const barData = [...zones]
    .sort((a, b) => b.metrics.land_surface_temp_c - a.metrics.land_surface_temp_c)
    .map((zone) => ({
      id: zone.id,
      name: chartLabel(zone.name),
      fullName: zone.name,
      lst: zone.metrics.land_surface_temp_c,
      ndvi: zone.metrics.ndvi,
      vegetation_pct: zone.metrics.vegetation_pct,
      score: zone.priority_score,
      priority_level: zone.priority_level,
      fill: getPriorityMeta(zone.priority_level).mapColor,
    }))

  const scatterData = zones.map((zone) => ({
    id: zone.id,
    name: chartLabel(zone.name),
    fullName: zone.name,
    x: zone.metrics.ndvi,
    y: zone.metrics.land_surface_temp_c,
    lst: zone.metrics.land_surface_temp_c,
    ndvi: zone.metrics.ndvi,
    vegetation_pct: zone.metrics.vegetation_pct,
    score: zone.priority_score,
    priority_level: zone.priority_level,
    fill: getPriorityMeta(zone.priority_level).mapColor,
  }))

  const axisTick = {
    fill: '#64748b',
    fontSize: 9,
    fontFamily: 'JetBrains Mono, monospace',
  }

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <GlassCard className="p-4 sm:p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <BarChart3 size={14} className="text-thermal-300" />
              <h3 className="text-sm font-semibold">Surface heat ranking</h3>
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              Land-surface temperature by zone, coloured by priority.
            </p>
          </div>
          <span className="chip shrink-0">LST</span>
        </div>

        <div className="mt-5 h-[280px] w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={barData} margin={{ top: 14, right: 6, left: -22, bottom: 0 }}>
              <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 4" vertical={false} />
              <XAxis
                dataKey="name"
                tick={axisTick}
                axisLine={{ stroke: 'rgba(148,163,184,0.1)' }}
                tickLine={false}
                interval={0}
                angle={-16}
                textAnchor="end"
                height={44}
              />
              <YAxis
                domain={[30, 45]}
                tick={axisTick}
                axisLine={false}
                tickLine={false}
                unit="°"
                width={44}
              />
              <Tooltip
                content={<ChartTooltip />}
                cursor={{ fill: 'rgba(255,255,255,0.025)' }}
              />
              <ReferenceLine
                y={averageLst}
                stroke="rgba(148,163,184,0.35)"
                strokeDasharray="4 4"
                label={{
                  value: `avg ${formatTemp(averageLst)}`,
                  fill: '#94a3b8',
                  fontSize: 9,
                  position: 'insideTopRight',
                }}
              />
              <Bar
                dataKey="lst"
                radius={[4, 4, 0, 0]}
                maxBarSize={34}
                isAnimationActive={!reduceMotion}
              >
                {barData.map((entry) => (
                  <Cell key={entry.id} fill={entry.fill} fillOpacity={0.8} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
        <p className="mt-2 font-mono text-[8px] uppercase tracking-[0.12em] text-slate-700">
          Synthetic demo values · higher is hotter
        </p>
      </GlassCard>

      <GlassCard className="p-4 sm:p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <CircleDot size={14} className="text-frost-300" />
              <h3 className="text-sm font-semibold">Vegetation vs surface heat</h3>
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              Each point is a zone. Screening thresholds are marked.
            </p>
          </div>
          <span className="chip shrink-0">NDVI / LST</span>
        </div>

        <div className="mt-5 h-[280px] w-full" aria-hidden="true">
          <ResponsiveContainer width="100%" height="100%">
            <ScatterChart margin={{ top: 16, right: 12, left: -18, bottom: 4 }}>
              <CartesianGrid stroke="rgba(148,163,184,0.08)" strokeDasharray="3 4" />
              <XAxis
                type="number"
                dataKey="x"
                name="NDVI"
                domain={[0, 0.6]}
                tick={axisTick}
                axisLine={{ stroke: 'rgba(148,163,184,0.1)' }}
                tickLine={false}
                tickFormatter={(value) => value.toFixed(1)}
                label={{
                  value: 'NDVI',
                  position: 'insideBottomRight',
                  offset: -2,
                  fill: '#64748b',
                  fontSize: 9,
                }}
              />
              <YAxis
                type="number"
                dataKey="y"
                name="LST"
                domain={[30, 45]}
                tick={axisTick}
                axisLine={false}
                tickLine={false}
                tickFormatter={(value) => `${value}°`}
                width={42}
              />
              <Tooltip content={<ChartTooltip />} cursor={{ strokeDasharray: '3 3', stroke: 'rgba(148,163,184,0.2)' }} />
              <ReferenceLine x={0.2} stroke="rgba(52,211,153,0.35)" strokeDasharray="4 4" />
              <ReferenceLine y={38} stroke="rgba(255,107,53,0.3)" strokeDasharray="4 4" />
              <Scatter
                data={scatterData}
                isAnimationActive={!reduceMotion}
                shape={<ScatterDot />}
              />
            </ScatterChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[8px] uppercase tracking-[0.1em] text-slate-700">
          <span>NDVI &lt; 0.20 · vegetation stress</span>
          <span>LST &gt; 38°C · elevated heat</span>
        </div>
      </GlassCard>
    </div>
  )
}
