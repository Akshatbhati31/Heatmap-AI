import { useEffect } from 'react'
import {
  ArrowLeft,
  ArrowUpRight,
  Calendar,
  Database,
  Layers,
  MapPinned,
  ShieldCheck,
  Sparkles,
  Thermometer,
} from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import MetricGrid from '../components/analysis/MetricGrid'
import RecommendationCard from '../components/planner/RecommendationCard'
import GlassCard from '../components/ui/GlassCard'
import PriorityBadge from '../components/ui/PriorityBadge'
import ErrorState from '../components/ui/ErrorState'
import LoadingState from '../components/ui/LoadingState'
import EmptyState from '../components/ui/EmptyState'
import { useAnalysis } from '../hooks/useAnalysis'
import { cn } from '../utils/cn'
import { formatPercent, formatTemp, shortZoneName } from '../utils/format'
import { getPriorityMeta } from '../utils/priority'

export default function NeighborhoodPage() {
  const { zoneId } = useParams()
  const { analysis, status, error, ensureAnalysis, refresh } = useAnalysis()

  useEffect(() => {
    if (!analysis && status === 'idle') ensureAnalysis()
  }, [analysis, status, ensureAnalysis])

  if (!analysis && error) {
    return (
      <ErrorState
        message={error}
        onRetry={() => refresh()}
        retrying={status === 'loading'}
      />
    )
  }

  if (!analysis) return <LoadingState />

  const zone = analysis.zones.find((item) => item.id === zoneId)
  if (!zone) {
    return (
      <div className="page-shell">
        <EmptyState
          title="Zone not found"
          description={`No zone with ID "${zoneId}" is present in the current demo analysis.`}
          action={
            <Link to="/dashboard" className="btn-secondary">
              Back to dashboard
            </Link>
          }
        />
      </div>
    )
  }

  const meta = getPriorityMeta(zone.priority_level)
  const criticalDrivers = zone.drivers.filter((driver) => driver.severity === 'high')

  return (
    <div className="page-shell">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/dashboard"
          className="inline-flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.14em] text-slate-500 transition hover:text-frost-300"
        >
          <ArrowLeft size={12} />
          Back to command centre
        </Link>
        <div className="flex items-center gap-2">
          <Link
            to={`/dashboard?zone=${zone.id}`}
            className="btn-secondary px-3 py-2 text-xs"
          >
            <MapPinned size={13} />
            View on map
          </Link>
          <Link to="/planner" className="btn-primary px-3 py-2 text-xs">
            Plan cooling actions
            <ArrowUpRight size={13} />
          </Link>
        </div>
      </div>

      <GlassCard className="mt-5 p-5 sm:p-7">
        <div className="grid gap-7 lg:grid-cols-[1.15fr_.85fr]">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="eyebrow">Zone dossier</span>
              <PriorityBadge level={zone.priority_level} />
              <span className="chip">{zone.is_synthetic ? 'Synthetic demo' : 'Observed'}</span>
            </div>
            <h1 className="mt-3 text-3xl font-semibold sm:text-4xl">{zone.name}</h1>
            <p className="mt-2 font-mono text-[10px] uppercase tracking-[0.14em] text-slate-600">
              {zone.id} · {zone.data_source}
            </p>

            <div className="mt-6 grid gap-3 sm:grid-cols-3">
              <div className="glass-inset p-3.5">
                <div className="flex items-center gap-1.5">
                  <Thermometer size={12} className="text-thermal-300" />
                  <p className="data-label">Surface temp</p>
                </div>
                <p className="mt-2 font-display text-2xl font-semibold text-thermal-300">
                  {formatTemp(zone.metrics.land_surface_temp_c)}
                </p>
                <p className="mt-1 text-[10px] text-slate-600">Not air temperature</p>
              </div>
              <div className="glass-inset p-3.5">
                <div className="flex items-center gap-1.5">
                  <Layers size={12} className="text-frost-300" />
                  <p className="data-label">Built-up</p>
                </div>
                <p className="mt-2 font-display text-2xl font-semibold text-frost-300">
                  {formatPercent(zone.metrics.built_up_pct)}
                </p>
                <p className="mt-1 text-[10px] text-slate-600">Illustrative coverage</p>
              </div>
              <div className="glass-inset p-3.5">
                <div className="flex items-center gap-1.5">
                  <ShieldCheck size={12} className="text-emerald-300" />
                  <p className="data-label">Data quality</p>
                </div>
                <p className="mt-2 font-display text-lg font-semibold text-emerald-300">
                  Synthetic
                </p>
                <p className="mt-1 text-[10px] text-slate-600">{zone.data_quality}</p>
              </div>
            </div>
          </div>

          <div className="flex items-center justify-between gap-5 rounded-2xl border border-white/[0.07] bg-ink-950/40 p-5">
            <div
              className="priority-ring h-28 w-28 shrink-0"
              style={{ '--score': zone.priority_score, '--ring-color': meta.ringColor }}
            >
              <div className="text-center">
                <p className="font-display text-3xl font-semibold leading-none text-white">
                  {zone.priority_score}
                </p>
                <p className="mt-1.5 font-mono text-[8px] uppercase tracking-[0.12em] text-slate-500">
                  priority
                </p>
              </div>
            </div>
            <div>
              <p className="data-label">Heat priority</p>
              <p className="mt-1 font-display text-xl font-semibold capitalize text-slate-100">
                {zone.priority_level}
              </p>
              <p className="mt-2 max-w-[190px] text-[11px] leading-relaxed text-slate-500">
                Transparent weighted score from five environmental measurements.
              </p>
              <Link
                to="/methodology"
                className="mt-3 inline-flex items-center gap-1 font-mono text-[9px] uppercase tracking-[0.1em] text-frost-300/80 transition hover:text-frost-300"
              >
                Scoring method
                <ArrowUpRight size={11} />
              </Link>
            </div>
          </div>
        </div>
      </GlassCard>

      <div className="mt-4">
        <MetricGrid metrics={zone.metrics} />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-[1.08fr_.92fr]">
        <GlassCard className="p-5">
          <div className="flex items-center justify-between gap-3">
            <div>
              <p className="data-label">Contributing factors</p>
              <h2 className="mt-1 text-lg font-semibold">Why this zone is hot</h2>
            </div>
            <span className="chip">{criticalDrivers.length} high severity</span>
          </div>

          <div className="mt-4 space-y-2.5">
            {zone.drivers.map((driver) => {
              const severity =
                driver.severity === 'high'
                  ? { dot: 'bg-rose-400', text: 'text-rose-300', bg: 'bg-rose-500/[0.06]' }
                  : driver.severity === 'moderate'
                    ? { dot: 'bg-amber-300', text: 'text-amber-200', bg: 'bg-amber-400/[0.05]' }
                    : { dot: 'bg-emerald-400', text: 'text-emerald-300', bg: 'bg-emerald-400/[0.05]' }
              return (
                <div
                  key={driver.key}
                  className="rounded-xl border border-white/[0.06] bg-white/[0.018] p-3.5"
                >
                  <div className="flex items-start gap-2.5">
                    <span className={cn('mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full', severity.dot)} />
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-[12px] font-medium text-slate-200">{driver.label}</p>
                        <span className={cn('font-mono text-[8px] uppercase tracking-[0.1em]', severity.text)}>
                          {driver.severity}
                        </span>
                      </div>
                      <p className="mt-1 text-[11px] leading-relaxed text-slate-500">{driver.detail}</p>
                      <div className="mt-2 flex flex-wrap gap-1.5">
                        {driver.evidence.map((evidence) => (
                          <span
                            key={evidence}
                            className={cn(
                              'rounded-md border border-white/[0.05] px-2 py-0.5 font-mono text-[8px] text-slate-500',
                              severity.bg,
                            )}
                          >
                            {evidence}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        </GlassCard>

        <div className="space-y-4">
          <GlassCard className="border-gradient p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Sparkles size={14} className="text-frost-300" />
                <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-400">
                  {zone.insight_source === 'gemini' ? 'Gemini explanation' : 'Deterministic explanation'}
                </p>
              </div>
              <span className="chip">
                {zone.insight_source === 'gemini' ? 'Cloud AI' : 'Local fallback'}
              </span>
            </div>
            <p className="mt-3 text-xs leading-relaxed text-slate-400">{zone.ai_insight}</p>
            <p className="mt-3 font-mono text-[8px] uppercase tracking-[0.1em] text-slate-700">
              Grounded in the supplied metrics · no fabricated measurements
            </p>
          </GlassCard>

          <GlassCard className="p-5">
            <p className="data-label">Data lineage</p>
            <div className="mt-3 space-y-3">
              <div className="flex items-start gap-2.5">
                <Database size={13} className="mt-0.5 shrink-0 text-slate-600" />
                <div>
                  <p className="text-[10px] text-slate-500">Source</p>
                  <p className="mt-0.5 text-[11px] text-slate-300">{zone.data_source}</p>
                </div>
              </div>
              <div className="flex items-start gap-2.5">
                <Calendar size={13} className="mt-0.5 shrink-0 text-slate-600" />
                <div>
                  <p className="text-[10px] text-slate-500">Acquisition date</p>
                  <p className="mt-0.5 text-[11px] text-slate-300">
                    {zone.acquisition_date ?? 'Not applicable — synthetic demo data'}
                  </p>
                </div>
              </div>
              <div className="flex items-start gap-2.5">
                <ShieldCheck size={13} className="mt-0.5 shrink-0 text-slate-600" />
                <div>
                  <p className="text-[10px] text-slate-500">Quality label</p>
                  <p className="mt-0.5 font-mono text-[10px] text-slate-300">{zone.data_quality}</p>
                </div>
              </div>
            </div>
            <p className="mt-3 border-t border-white/[0.05] pt-3 text-[10px] leading-relaxed text-slate-600">
              {analysis.disclaimer}
            </p>
          </GlassCard>
        </div>
      </div>

      <div className="mt-6 flex items-end justify-between gap-4">
        <div>
          <p className="data-label">Cooling actions</p>
          <h2 className="mt-1 text-xl font-semibold">Ranked candidate interventions</h2>
          <p className="mt-1 text-xs text-slate-500">
            Derived from this zone’s measurements. Not costed or field-validated.
          </p>
        </div>
        <span className="chip hidden sm:inline-flex">{zone.recommendations.length} actions</span>
      </div>

      <div className="mt-4 grid gap-3 xl:grid-cols-2">
        {zone.recommendations.map((item) => (
          <RecommendationCard
            key={item.id}
            item={item}
            zone={zone}
            highlighted={item.rank === 1}
          />
        ))}
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/[0.05] bg-white/[0.015] px-4 py-3">
        <p className="font-mono text-[8px] uppercase tracking-[0.1em] text-slate-700">
          Source zone · {shortZoneName(zone.name)} · {zone.id}
        </p>
        <Link
          to={`/planner?zone=${zone.id}`}
          className="inline-flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.12em] text-emerald-300/80 transition hover:text-emerald-200"
        >
          Build a cooling plan
          <ArrowUpRight size={11} />
        </Link>
      </div>
    </div>
  )
}
