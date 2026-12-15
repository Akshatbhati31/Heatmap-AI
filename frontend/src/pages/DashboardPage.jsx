import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import { AlertTriangle, ArrowRight, Download, Loader2, RefreshCw } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import SummaryCards from '../components/dashboard/SummaryCards'
import ZoneRanking from '../components/dashboard/ZoneRanking'
import ZoneDetailPanel from '../components/dashboard/ZoneDetailPanel'
import ErrorState from '../components/ui/ErrorState'
import LoadingState from '../components/ui/LoadingState'
import { useAnalysis } from '../hooks/useAnalysis'
import { downloadJson, formatDateTime, formatTemp } from '../utils/format'

const HeatMap = lazy(() => import('../components/dashboard/HeatMap'))
const DashboardCharts = lazy(() => import('../components/dashboard/DashboardCharts'))

function MapFallback() {
  return (
    <div className="map-shell relative grid h-[440px] place-items-center rounded-[14px] border border-line-soft sm:h-[560px] lg:h-[640px]">
      <p className="flex items-center gap-2 text-sm text-ink-3" role="status">
        <Loader2 size={15} className="animate-spin" aria-hidden="true" />
        Loading the map
      </p>
    </div>
  )
}

function ChartsFallback() {
  return (
    <div className="grid gap-4 lg:grid-cols-2" role="status" aria-label="Loading charts">
      <div className="skeleton h-[380px] rounded-[14px]" />
      <div className="skeleton h-[380px] rounded-[14px]" />
    </div>
  )
}

export default function DashboardPage() {
  const { analysis, status, error, ensureAnalysis, refresh, restored, mode } = useAnalysis()
  const [searchParams, setSearchParams] = useSearchParams()
  const queryZone = searchParams.get('zone')
  const [selectedId, setSelectedId] = useState(queryZone)

  useEffect(() => {
    if (!analysis && status === 'idle') ensureAnalysis()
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
    return <ErrorState message={error} onRetry={() => refresh()} retrying={status === 'loading'} />
  }
  if (!analysis) return <LoadingState mode={mode} />

  const isRefreshing = status === 'loading'

  return (
    <div className="page-shell">
      <header className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <p className="kicker">
            <span className="h-1.5 w-1.5 rounded-full bg-vermilion" aria-hidden="true" />
            {analysis.city} ·{' '}
            {analysis.data_mode === 'live' || analysis.zones?.[0]?.is_synthetic === false
              ? 'satellite analysis'
              : 'demo analysis'}
          </p>
          <h1 className="display-lg mt-3">Heat priority, zone by zone</h1>
          <p className="num mt-3 text-sm text-ink-2 lg:hidden">
            {analysis.summary.zones_analyzed} zones · {analysis.summary.critical_hotspots} critical · mean of zone means LST{' '}
            {formatTemp(analysis.summary.average_land_surface_temp_c)}
          </p>
          <p className="mt-3 hidden max-w-[60ch] text-[15px] leading-relaxed text-ink-2 lg:block">
            Each zone is scored from five surface measurements. Select one on the map or in the list to see
            what drives its score and which actions it qualifies for.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="mr-1 hidden text-xs text-ink-3 sm:inline" aria-live="polite">
            {isRefreshing ? 'Refreshing…' : `Updated ${formatDateTime(analysis.generated_at)}`}
          </span>
          <button type="button" onClick={refresh} disabled={isRefreshing} className="btn btn-secondary btn-sm">
            <RefreshCw size={15} className={isRefreshing ? 'animate-spin' : ''} aria-hidden="true" />
            {isRefreshing ? 'Refreshing' : 'Refresh'}
          </button>
          <button
            type="button"
            onClick={() => downloadJson(analysis, `heatmap-ai-${analysis.analysis_id}.json`)}
            className="btn btn-secondary btn-sm"
          >
            <Download size={15} aria-hidden="true" />
            Export JSON
          </button>
          <Link to="/planner" className="btn btn-primary btn-sm">
            Cooling planner
            <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </div>
      </header>

      {restored && (
        <div
          role="status"
          className="mt-6 rounded-[10px] border border-heat-high/40 bg-[#FBEDE4] px-4 py-3 text-sm text-ink-2"
        >
          Restored from previous session — refresh to update.{' '}
          <button type="button" onClick={refresh} className="font-medium text-ink underline">
            Refresh
          </button>
        </div>
      )}
      {error && (
        <div role="alert" className="mt-6 flex flex-wrap items-center gap-3 rounded-[12px] border border-heat-high/40 bg-[#FBEDE4] px-4 py-3 text-sm text-ink">
          <AlertTriangle size={16} className="shrink-0 text-heat-ink-high" aria-hidden="true" />
          <span className="flex-1">
            Refresh failed: {error} Showing the last successful analysis.
          </span>
          <button type="button" onClick={refresh} className="btn btn-quiet btn-sm">Try again</button>
        </div>
      )}

      <div className="mt-6 flex flex-col gap-4 lg:mt-8">
      <div className="order-2 lg:order-1">
        <SummaryCards analysis={analysis} />
      </div>

      <div className="order-1 grid gap-4 lg:order-2 lg:grid-cols-[320px_minmax(0,1fr)]">
        <div className="order-2 lg:order-1 lg:h-[640px]">
          <ZoneRanking zones={analysis.zones} selectedId={selectedZone?.id} onSelect={selectZone} className="h-full max-h-[520px] lg:max-h-none" />
        </div>
        <div className="order-1 min-w-0 lg:order-2">
          <Suspense fallback={<MapFallback />}>
            <HeatMap zones={analysis.zones} selectedId={selectedZone?.id} onSelect={selectZone} />
          </Suspense>
        </div>
      </div>
      </div>

      {selectedZone && (
        <div className="mt-4">
          <ZoneDetailPanel zone={selectedZone} scoringConfig={analysis.scoring_config} />
        </div>
      )}

      <section aria-labelledby="city-summary-title" className="mt-12 grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
        <div>
          <h2 id="city-summary-title" className="display-md">City reading</h2>
          <p className="mt-2 text-sm text-ink-3">
            {analysis.ai?.summary_source === 'gemini' || analysis.ai?.status === 'used'
              ? `Written by Gemini${analysis.ai?.model ? ` (${analysis.ai.model})` : ''} from the zone metrics.`
              : 'Written from rule-based templates. No language model involved.'}
          </p>
        </div>
        <p className="text-pretty text-lg leading-relaxed text-ink-2">{analysis.ai?.city_summary}</p>
      </section>

      <div className="mt-10">
        <Suspense fallback={<ChartsFallback />}>
          <DashboardCharts zones={analysis.zones} averageLst={analysis.summary.average_land_surface_temp_c} />
        </Suspense>
      </div>

      <p className="num mt-10 flex flex-wrap justify-between gap-2 border-t border-line pt-4 text-xs text-ink-3">
        <span>
          {analysis.analysis_id} · scoring {analysis.scoring_config?.method} v{analysis.scoring_config?.version}
        </span>
        {import.meta.env.DEV && <span>Browser → Analysis API :8000 → Geospatial :8001</span>}
      </p>
    </div>
  )
}
