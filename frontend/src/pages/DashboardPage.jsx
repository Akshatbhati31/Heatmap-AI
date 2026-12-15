import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  ArrowUpRight,
  Download,
  Layers,
  Loader2,
  RefreshCw,
  Sparkles,
} from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import DataProvenance from '../components/dashboard/DataProvenance'
import SummaryCards from '../components/dashboard/SummaryCards'
import ZoneRanking from '../components/dashboard/ZoneRanking'
import ZoneDetailPanel from '../components/dashboard/ZoneDetailPanel'
import GlassCard from '../components/ui/GlassCard'
import ErrorState from '../components/ui/ErrorState'
import LoadingState from '../components/ui/LoadingState'
import { useAnalysis } from '../hooks/useAnalysis'
import { downloadJson, formatDateTime } from '../utils/format'
import { cn } from '../utils/cn'

const HeatMap = lazy(() => import('../components/dashboard/HeatMap'))
const DashboardCharts = lazy(() => import('../components/dashboard/DashboardCharts'))

function MapFallback() {
  return (
    <div className="relative h-[520px] overflow-hidden rounded-2xl border border-white/[0.07] bg-ink-950 lg:h-[590px]">
      <div className="skeleton absolute inset-0 rounded-none opacity-40" />
      <div className="absolute inset-0 grid place-items-center">
        <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-ink-950/80 px-3 py-2 font-mono text-[9px] uppercase tracking-[0.14em] text-slate-500">
          <Loader2 size={12} className="animate-spin" />
          Loading map engine
        </div>
      </div>
    </div>
  )
}

function ChartsFallback() {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <div className="skeleton h-[380px] rounded-2xl" />
      <div className="skeleton h-[380px] rounded-2xl" />
    </div>
  )
}

export default function DashboardPage() {
  const { analysis, status, error, ensureAnalysis, refresh } = useAnalysis()
  const [searchParams, setSearchParams] = useSearchParams()
  const queryZone = searchParams.get('zone')
  const [selectedId, setSelectedId] = useState(queryZone)

  useEffect(() => {
    if (!analysis && status === 'idle') {
      ensureAnalysis()
    }
  }, [analysis, status, ensureAnalysis])

  useEffect(() => {
    if (!analysis?.zones?.length) return
    const ids = new Set(analysis.zones.map((zone) => zone.id))
    const next =
      (queryZone && ids.has(queryZone) && queryZone) ||
      (selectedId && ids.has(selectedId) && selectedId) ||
      analysis.zones[0].id

    if (next !== selectedId) setSelectedId(next)
  }, [analysis, queryZone, selectedId])

  const selectedZone = useMemo(() => {
    if (!analysis?.zones) return null
    return analysis.zones.find((zone) => zone.id === selectedId) ?? analysis.zones[0]
  }, [analysis, selectedId])

  const selectZone = (id) => {
    setSelectedId(id)
    const next = new URLSearchParams(searchParams)
    next.set('zone', id)
    setSearchParams(next, { replace: true })
  }

  if (!analysis && error) {
    return (
      <ErrorState
        message={error}
        onRetry={() => refresh()}
        retrying={status === 'loading'}
      />
    )
  }

  if (!analysis) {
    return <LoadingState />
  }

  const isRefreshing = status === 'loading'
  const aiStatus = analysis.ai?.status
  const aiBadge =
    aiStatus === 'used'
      ? { label: 'Gemini', className: 'border-frost-300/20 text-frost-300' }
      : aiStatus === 'fallback'
        ? { label: 'Fallback', className: 'border-amber-300/20 text-amber-200' }
        : { label: 'Deterministic', className: 'border-emerald-300/20 text-emerald-200' }

  return (
    <div className="page-shell">
      <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="eyebrow">Command centre</span>
            <span className="chip border-thermal-400/20 bg-thermal-500/[0.05] text-thermal-200">
              Demo analysis
            </span>
          </div>
          <h1 className="mt-3 text-3xl font-semibold sm:text-4xl">
            Urban heat intelligence
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-400">
            {analysis.city} · {analysis.summary.zones_analyzed} synthetic zones screened
            for surface heat, vegetation stress and built-up intensity.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="hidden font-mono text-[9px] uppercase tracking-[0.12em] text-slate-600 sm:inline">
            {isRefreshing ? 'Refreshing' : `Updated ${formatDateTime(analysis.generated_at)}`}
          </span>
          <button
            type="button"
            onClick={refresh}
            disabled={isRefreshing}
            className="btn-secondary px-3.5 py-2.5 text-xs disabled:cursor-wait disabled:opacity-60"
          >
            <RefreshCw size={13} className={isRefreshing ? 'animate-spin' : ''} />
            {isRefreshing ? 'Refreshing' : 'Refresh'}
          </button>
          <button
            type="button"
            onClick={() => downloadJson(analysis, `heatmap-ai-${analysis.analysis_id}.json`)}
            className="btn-secondary px-3.5 py-2.5 text-xs"
          >
            <Download size={13} />
            Export JSON
          </button>
          <Link to="/planner" className="btn-primary px-3.5 py-2.5 text-xs">
            Cooling planner
            <ArrowUpRight size={13} />
          </Link>
        </div>
      </div>

      {error && (
        <div className="mt-5 flex flex-wrap items-center gap-3 rounded-xl border border-amber-300/20 bg-amber-400/[0.055] px-3.5 py-2.5 text-[11px] text-amber-100/80">
          <AlertTriangle size={13} className="shrink-0 text-amber-300" />
          <span className="flex-1">Refresh failed: {error} Showing the last successful analysis.</span>
          <button
            type="button"
            onClick={refresh}
            className="font-mono text-[9px] uppercase tracking-[0.1em] text-amber-200 underline-offset-4 hover:underline"
          >
            Retry
          </button>
        </div>
      )}

      <div className="mt-5">
        <DataProvenance analysis={analysis} />
      </div>

      <div className="mt-4">
        <SummaryCards summary={analysis.summary} />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1.46fr_.74fr]">
        <GlassCard className="p-0">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.06] px-4 py-3.5">
            <div className="flex items-center gap-2">
              <Layers size={14} className="text-frost-300" />
              <div>
                <h2 className="text-sm font-semibold">Heat atlas</h2>
                <p className="text-[10px] text-slate-500">
                  Thermal priority polygons and intervention markers
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <span className="chip">Synthetic geometry</span>
              {selectedZone && (
                <span className="hidden font-mono text-[9px] text-slate-500 sm:inline">
                  Focus · {selectedZone.id}
                </span>
              )}
            </div>
          </div>

          <div className="p-2">
            <Suspense fallback={<MapFallback />}>
              <HeatMap
                zones={analysis.zones}
                selectedId={selectedZone?.id}
                onSelect={selectZone}
              />
            </Suspense>
          </div>
        </GlassCard>

        <GlassCard className="p-4 sm:p-5">
          <ZoneRanking
            zones={analysis.zones}
            selectedId={selectedZone?.id}
            onSelect={selectZone}
          />
        </GlassCard>
      </div>

      {selectedZone && (
        <GlassCard className="mt-4 p-5 sm:p-6">
          <ZoneDetailPanel zone={selectedZone} />
        </GlassCard>
      )}

      <GlassCard className="mt-4 border-gradient p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start">
          <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-frost-300/20 bg-frost-400/[0.07] text-frost-300">
            <Sparkles size={17} />
          </span>
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-500">
                Intelligence summary
              </p>
              <span
                className={cn(
                  'rounded-full border px-2 py-0.5 font-mono text-[8px] uppercase tracking-[0.1em]',
                  aiBadge.className,
                )}
              >
                {aiBadge.label}
              </span>
              {analysis.ai?.model && (
                <span className="font-mono text-[8px] text-slate-700">{analysis.ai.model}</span>
              )}
            </div>
            <p className="mt-2 max-w-4xl text-[13px] leading-relaxed text-slate-300">
              {analysis.ai?.city_summary}
            </p>
            <p className="mt-2 font-mono text-[8px] uppercase tracking-[0.1em] text-slate-700">
              {analysis.ai?.message}
            </p>
          </div>
        </div>
      </GlassCard>

      <div className="mt-4">
        <Suspense fallback={<ChartsFallback />}>
          <DashboardCharts
            zones={analysis.zones}
            averageLst={analysis.summary.average_land_surface_temp_c}
          />
        </Suspense>
      </div>

      <div className="mt-6 flex flex-col items-start justify-between gap-2 rounded-xl border border-white/[0.05] bg-white/[0.015] px-4 py-3 sm:flex-row sm:items-center">
        <p className="font-mono text-[8px] uppercase tracking-[0.12em] text-slate-700">
          Response · {analysis.analysis_id} · scoring v{analysis.scoring_config?.version}
        </p>
        <p className="font-mono text-[8px] uppercase tracking-[0.12em] text-slate-700">
          Browser → ML &amp; AI :8000 → Geospatial :8001
        </p>
      </div>
    </div>
  )
}
