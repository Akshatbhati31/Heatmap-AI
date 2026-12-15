import { useEffect, useMemo, useState } from 'react'
import {
  AlertTriangle,
  ArrowUpRight,
  Check,
  ClipboardList,
  Download,
  Leaf,
  Plus,
  SlidersHorizontal,
  Trash2,
} from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import RecommendationCard from '../components/planner/RecommendationCard'
import EmptyState from '../components/ui/EmptyState'
import ErrorState from '../components/ui/ErrorState'
import GlassCard from '../components/ui/GlassCard'
import LoadingState from '../components/ui/LoadingState'
import { INTERVENTION_TYPES } from '../data/methodology'
import { useAnalysis } from '../hooks/useAnalysis'
import { useShortlist } from '../hooks/useShortlist'
import { cn } from '../utils/cn'
import { downloadJson, formatDateTime, shortZoneName } from '../utils/format'

const PRIORITY_ORDER = { high: 0, medium: 1, low: 2 }
const PRIORITY_FILTERS = [
  { key: 'all', label: 'All' },
  { key: 'high', label: 'High' },
  { key: 'medium', label: 'Medium' },
  { key: 'low', label: 'Low' },
]

const selectClass =
  'h-9 rounded-lg border border-white/10 bg-ink-900 px-3 text-xs text-slate-300 outline-none transition focus:border-frost-300/40'

export default function PlannerPage() {
  const { analysis, status, error, ensureAnalysis, refresh } = useAnalysis()
  const [searchParams, setSearchParams] = useSearchParams()
  const initialZone = searchParams.get('zone') ?? 'all'
  const [zoneFilter, setZoneFilter] = useState(initialZone)
  const [priorityFilter, setPriorityFilter] = useState('all')
  const [actionFilter, setActionFilter] = useState('all')
  const shortlist = useShortlist()

  useEffect(() => {
    if (!analysis && status === 'idle') ensureAnalysis()
  }, [analysis, status, ensureAnalysis])

  useEffect(() => {
    if (
      analysis &&
      zoneFilter !== 'all' &&
      !analysis.zones.some((zone) => zone.id === zoneFilter)
    ) {
      setZoneFilter('all')
    }
  }, [analysis, zoneFilter])

  const items = useMemo(() => {
    if (!analysis) return []
    return analysis.zones.flatMap((zone) =>
      zone.recommendations.map((item) => ({
        ...item,
        key: `${zone.id}::${item.id}`,
        zone,
      })),
    )
  }, [analysis])

  const actions = useMemo(() => {
    const seen = new Set()
    return items
      .filter((item) => {
        if (seen.has(item.id)) return false
        seen.add(item.id)
        return true
      })
      .map((item) => ({
        id: item.id,
        label: INTERVENTION_TYPES[item.id]?.label ?? item.action,
      }))
      .sort((a, b) => a.label.localeCompare(b.label))
  }, [items])

  const filtered = useMemo(() => {
    return items
      .filter((item) => zoneFilter === 'all' || item.zone.id === zoneFilter)
      .filter((item) => priorityFilter === 'all' || item.priority === priorityFilter)
      .filter((item) => actionFilter === 'all' || item.id === actionFilter)
      .sort((a, b) => {
        const priorityDelta = PRIORITY_ORDER[a.priority] - PRIORITY_ORDER[b.priority]
        if (priorityDelta !== 0) return priorityDelta
        if (b.zone.priority_score !== a.zone.priority_score) {
          return b.zone.priority_score - a.zone.priority_score
        }
        return a.rank - b.rank
      })
  }, [items, zoneFilter, priorityFilter, actionFilter])

  const shortlisted = useMemo(
    () => items.filter((item) => shortlist.has(item.key)),
    [items, shortlist],
  )

  const highPriorityCount = items.filter((item) => item.priority === 'high').length
  const zonesWithActions = new Set(items.map((item) => item.zone.id)).size

  const exportPlan = () => {
    if (!analysis || shortlisted.length === 0) return
    const payload = {
      analysis_id: analysis.analysis_id,
      city: analysis.city,
      exported_at: new Date().toISOString(),
      source_analysis_generated_at: analysis.generated_at,
      data_source: analysis.data_source,
      disclaimer: analysis.disclaimer,
      action_count: shortlisted.length,
      actions: shortlisted.map((item) => ({
        action_id: item.id,
        action: item.action,
        priority: item.priority,
        rank_within_zone: item.rank,
        reason: item.reason,
        evidence: item.evidence,
        implementation_complexity: item.implementation_complexity,
        complexity_note: item.complexity_note,
        zone: {
          id: item.zone.id,
          name: item.zone.name,
          priority_score: item.zone.priority_score,
          priority_level: item.zone.priority_level,
          metrics: item.zone.metrics,
        },
      })),
    }
    downloadJson(payload, `heatmap-ai-cooling-plan-${analysis.analysis_id}.json`)
  }

  const resetFilters = () => {
    setZoneFilter('all')
    setPriorityFilter('all')
    setActionFilter('all')
    const params = new URLSearchParams(searchParams)
    params.delete('zone')
    setSearchParams(params, { replace: true })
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

  if (!analysis) return <LoadingState />

  return (
    <div className="page-shell">
      <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="eyebrow">Cooling action planner</span>
            <span className="chip">{analysis.city}</span>
          </div>
          <h1 className="mt-3 text-3xl font-semibold sm:text-4xl">
            Turn heat evidence into a shortlist
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-400">
            Candidate actions are ranked from each zone’s measurements. Add actions to
            a working plan, then export the evidence package for review.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={shortlist.clear}
            disabled={shortlisted.length === 0}
            className="btn-secondary px-3.5 py-2.5 text-xs disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Trash2 size={13} />
            Clear plan
          </button>
          <button
            type="button"
            onClick={exportPlan}
            disabled={shortlisted.length === 0}
            className="btn-primary px-3.5 py-2.5 text-xs disabled:cursor-not-allowed disabled:opacity-40"
          >
            <Download size={13} />
            Export shortlist
          </button>
        </div>
      </div>

      <div className="mt-5 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          {
            label: 'Candidate actions',
            value: items.length,
            hint: 'Across all zones',
            icon: ClipboardList,
          },
          {
            label: 'High priority',
            value: highPriorityCount,
            hint: 'Rule-based ranking',
            icon: AlertTriangle,
          },
          {
            label: 'Zones covered',
            value: zonesWithActions,
            hint: 'With at least one action',
            icon: Leaf,
          },
          {
            label: 'In working plan',
            value: shortlisted.length,
            hint: 'Saved on this device',
            icon: Check,
          },
        ].map((stat) => {
          const Icon = stat.icon
          return (
            <GlassCard key={stat.label} className="p-4">
              <div className="flex items-start justify-between gap-2">
                <p className="data-label">{stat.label}</p>
                <Icon size={13} className="text-slate-600" />
              </div>
              <p className="mt-3 font-display text-2xl font-semibold text-slate-100">{stat.value}</p>
              <p className="mt-0.5 text-[10px] text-slate-600">{stat.hint}</p>
            </GlassCard>
          )
        })}
      </div>

      <GlassCard className="mt-4 p-3">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            <span className="mr-1 inline-flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.12em] text-slate-600">
              <SlidersHorizontal size={12} />
              Filter
            </span>
            <label className="sr-only" htmlFor="zone-filter">
              Filter by zone
            </label>
            <select
              id="zone-filter"
              value={zoneFilter}
              onChange={(event) => {
                const value = event.target.value
                setZoneFilter(value)
                const params = new URLSearchParams(searchParams)
                if (value === 'all') params.delete('zone')
                else params.set('zone', value)
                setSearchParams(params, { replace: true })
              }}
              className={selectClass}
            >
              <option value="all">All zones</option>
              {analysis.zones.map((zone) => (
                <option key={zone.id} value={zone.id}>
                  {shortZoneName(zone.name)}
                </option>
              ))}
            </select>

            <label className="sr-only" htmlFor="action-filter">
              Filter by action type
            </label>
            <select
              id="action-filter"
              value={actionFilter}
              onChange={(event) => setActionFilter(event.target.value)}
              className={selectClass}
            >
              <option value="all">All action types</option>
              {actions.map((action) => (
                <option key={action.id} value={action.id}>
                  {action.label}
                </option>
              ))}
            </select>

            <div className="flex flex-wrap gap-1">
              {PRIORITY_FILTERS.map((item) => (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setPriorityFilter(item.key)}
                  aria-pressed={priorityFilter === item.key}
                  className={cn(
                    'rounded-md border px-2 py-1.5 font-mono text-[9px] uppercase tracking-[0.08em] transition',
                    priorityFilter === item.key
                      ? 'border-frost-300/25 bg-frost-400/[0.08] text-frost-200'
                      : 'border-white/[0.06] text-slate-500 hover:text-slate-300',
                  )}
                >
                  {item.label}
                </button>
              ))}
            </div>
          </div>

          <p className="font-mono text-[9px] uppercase tracking-[0.1em] text-slate-700">
            {filtered.length} of {items.length} actions · {shortlisted.length} shortlisted
          </p>
        </div>
      </GlassCard>

      <div className="mt-7 flex flex-wrap items-end justify-between gap-2">
        <div>
          <span className="eyebrow">Action queue</span>
          <h2 className="mt-1 text-lg font-semibold text-slate-100">Ranked cooling actions</h2>
        </div>
        <p className="font-mono text-[9px] uppercase tracking-[0.1em] text-slate-700">
          Ranked from each zone&rsquo;s heat signal
        </p>
      </div>

      {filtered.length === 0 ? (
        <div className="mt-4">
          <EmptyState
            title="No actions match these filters"
            description="Clear the filters to see the full ranked action set."
            action={
              <button type="button" onClick={resetFilters} className="btn-secondary">
                Reset filters
              </button>
            }
          />
        </div>
      ) : (
        <div className="mt-4 grid gap-3 xl:grid-cols-2">
          {filtered.map((item) => {
            const selected = shortlist.has(item.key)
            return (
              <RecommendationCard
                key={item.key}
                item={item}
                zone={item.zone}
                highlighted={selected}
                footer={
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Link
                      to={`/analysis/${item.zone.id}`}
                      className="inline-flex items-center gap-1 font-mono text-[9px] uppercase tracking-[0.1em] text-slate-500 transition hover:text-frost-300"
                    >
                      Inspect zone evidence
                      <ArrowUpRight size={10} />
                    </Link>
                    <button
                      type="button"
                      onClick={() => shortlist.toggle(item.key)}
                      aria-pressed={selected}
                      className={cn(
                        'inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 font-mono text-[9px] uppercase tracking-[0.08em] transition',
                        selected
                          ? 'border-emerald-300/25 bg-emerald-400/[0.09] text-emerald-200'
                          : 'border-white/10 bg-white/[0.03] text-slate-400 hover:border-emerald-300/25 hover:text-emerald-200',
                      )}
                    >
                      {selected ? <Check size={11} /> : <Plus size={11} />}
                      {selected ? 'In plan' : 'Add to plan'}
                    </button>
                  </div>
                }
              />
            )
          })}
        </div>
      )}

      <GlassCard className="mt-5 p-5">
        <div className="grid gap-5 md:grid-cols-3">
          <div>
            <div className="flex items-center gap-2">
              <Leaf size={14} className="text-emerald-300" />
              <p className="font-mono text-[9px] uppercase tracking-[0.14em] text-slate-400">
                Grounded
              </p>
            </div>
            <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
              Actions are triggered by the zone’s own LST, NDVI, NDBI, vegetation and
              built-up measurements.
            </p>
          </div>
          <div>
            <div className="flex items-center gap-2">
              <AlertTriangle size={14} className="text-amber-300" />
              <p className="font-mono text-[9px] uppercase tracking-[0.14em] text-slate-400">
                Not estimated
              </p>
            </div>
            <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
              Costs, guaranteed temperature reductions, land availability and
              implementation timelines are intentionally excluded.
            </p>
          </div>
          <div>
            <div className="flex items-center gap-2">
              <ClipboardList size={14} className="text-frost-300" />
              <p className="font-mono text-[9px] uppercase tracking-[0.14em] text-slate-400">
                Next step
              </p>
            </div>
            <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
              Export the shortlist and validate it with local planners, field surveys
              and community stakeholders.
            </p>
          </div>
        </div>
        <p className="mt-4 border-t border-white/[0.05] pt-3 font-mono text-[8px] uppercase tracking-[0.1em] text-slate-700">
          Source analysis {analysis.analysis_id} · {formatDateTime(analysis.generated_at)} · synthetic demo data
        </p>
      </GlassCard>
    </div>
  )
}
