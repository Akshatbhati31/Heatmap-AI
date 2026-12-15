import { useEffect, useMemo, useState } from 'react'
import { Check, ChevronDown, Download, ListChecks, Plus, Trash2, X } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import EmptyState from '../components/ui/EmptyState'
import ErrorState from '../components/ui/ErrorState'
import Drawer from '../components/ui/Drawer'
import GlassButton from '../components/ui/GlassButton'
import Segmented from '../components/ui/Segmented'
import LoadingState from '../components/ui/LoadingState'
import { INTERVENTION_TYPES } from '../data/methodology'
import { useAnalysis } from '../hooks/useAnalysis'
import { useShortlist } from '../hooks/useShortlist'
import { cn } from '../utils/cn'
import { actionIcon } from '../components/common/actionIcons'
import PriorityBadge from '../components/ui/PriorityBadge'
import { getActionPriorityMeta, getPriorityMeta } from '../utils/priority'
import { downloadJson, formatDateTime, formatTemp, shortZoneName } from '../utils/format'
import { plannerNamespaceKey } from '../utils/liveAnalysis'

const PRIORITY_ORDER = { high: 0, medium: 1, low: 2 }
const PRIORITY_FILTERS = [
  { value: 'all', label: 'All' },
  { value: 'high', label: 'High' },
  { value: 'medium', label: 'Medium' },
  { value: 'low', label: 'Low' },
]

function Select({ id, label, value, onChange, children }) {
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1.5 block text-[13px] font-medium text-ink-2">{label}</label>
      <div className="relative">
        <select id={id} value={value} onChange={onChange} className="field appearance-none pr-9">
          {children}
        </select>
        <ChevronDown size={15} className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-ink-3" aria-hidden="true" />
      </div>
    </div>
  )
}

function PlanList({ items, onRemove }) {
  return (
    <ol className="divide-y divide-line-soft">
      {items.map((item) => {
        const Icon = actionIcon(item.id)
        return (
          <li key={item.key} className="flex items-start gap-3 py-3">
            <span className="mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full bg-plaster-2 text-cool">
              <Icon size={15} aria-hidden="true" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-medium leading-snug text-ink">{item.action}</span>
              <span className="mt-0.5 flex items-center gap-1.5 text-xs text-ink-3">
                <span className="h-2 w-2 rounded-[2px]" style={{ background: getPriorityMeta(item.zone.priority_level).mapColor }} aria-hidden="true" />
                {shortZoneName(item.zone.name)} · {item.zone.priority_score}/100
              </span>
            </span>
            <button
              type="button"
              onClick={() => onRemove(item.key)}
              className="grid h-9 w-9 shrink-0 place-items-center rounded-full text-ink-3 hover:bg-plaster-2 hover:text-ink"
              aria-label={`Remove ${item.action} in ${shortZoneName(item.zone.name)} from the plan`}
            >
              <X size={15} aria-hidden="true" />
            </button>
          </li>
        )
      })}
    </ol>
  )
}

function ActionPriority({ level }) {
  const meta = getActionPriorityMeta(level)
  return (
    <span className={cn('inline-flex items-center gap-1.5 text-xs font-medium', meta.text)}>
      <span className="flex items-end gap-[2px]" aria-hidden="true">
        {[1, 2, 3].map((i) => (
          <span key={i} className={cn('w-[3px] rounded-[1px]', i <= meta.bars ? meta.dot : 'bg-plaster-3')} style={{ height: 5 + i * 2 }} />
        ))}
      </span>
      {meta.label}
    </span>
  )
}

function ActionRow({ item, selected, onToggle }) {
  const Icon = actionIcon(item.id)
  return (
    <li className={cn('grid gap-3 px-4 py-4 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-start sm:px-5', selected && 'bg-[#F1F7F5]')}>
      <div className="flex min-w-0 items-start gap-3">
        <span className={cn('mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-full', selected ? 'bg-cool text-paper' : 'bg-plaster-2 text-cool')}>
          <Icon size={15} aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
            <h4 className="text-[15px] font-semibold leading-snug text-ink">{item.action}</h4>
            <ActionPriority level={item.priority} />
          </div>
          <p className="mt-1 text-sm leading-relaxed text-ink-2">{item.reason}</p>
          {item.evidence?.length > 0 && (
            <p className="mt-2">
              <span className="sr-only">Evidence: </span>
              {item.evidence.map((evidence) => (
                <span key={evidence} className="num mb-1 mr-1.5 inline-block rounded-md bg-plaster-2 px-2 py-0.5 text-xs text-ink-2">
                  {evidence}
                </span>
              ))}
            </p>
          )}
          {item.implementation_complexity ? (
            <p className="mt-1 text-xs text-ink-3">Complexity: {item.implementation_complexity}</p>
          ) : (
            item.complexity_note && (
              <p className="mt-1 text-xs leading-relaxed text-ink-3">{item.complexity_note.replace(/^not estimated\.\s*/i, '')}</p>
            )
          )}
        </div>
      </div>
      <button
        type="button"
        onClick={() => onToggle(item.key)}
        aria-pressed={selected}
        aria-label={`${selected ? 'Remove from plan' : 'Add to plan'}: ${item.action}, ${shortZoneName(item.zone.name)}`}
        className={cn('btn btn-sm ml-11 justify-self-start sm:ml-0 sm:min-w-[132px]', selected ? 'bg-cool text-paper hover:bg-cool-ink' : 'btn-secondary')}
      >
        {selected ? <Check size={15} aria-hidden="true" /> : <Plus size={15} aria-hidden="true" />}
        {selected ? 'In your plan' : 'Add to plan'}
      </button>
    </li>
  )
}

function ZoneGroup({ zone, items, shortlist }) {
  return (
    <li className="plate overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-line-soft bg-plaster px-4 py-3 sm:px-5">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="h-3 w-3 shrink-0 rounded-[3px]" style={{ background: getPriorityMeta(zone.priority_level).mapColor }} aria-hidden="true" />
          <h3 className="text-base font-semibold text-ink">
            <Link to={`/analysis/${zone.id}`} className="hover:underline">{shortZoneName(zone.name)}</Link>
          </h3>
          <PriorityBadge level={zone.priority_level} />
        </div>
        <p className="num text-sm text-ink-2">
          {zone.priority_score}/100 · LST {formatTemp(zone.metrics.land_surface_temp_c)}
        </p>
      </div>
      <ol className="divide-y divide-line-soft">
        {items.map((item) => (
          <ActionRow key={item.key} item={item} selected={shortlist.has(item.key)} onToggle={shortlist.toggle} />
        ))}
      </ol>
    </li>
  )
}

export default function PlannerPage() {
  const { analysis, status, error, ensureAnalysis, refresh } = useAnalysis()
  const [searchParams, setSearchParams] = useSearchParams()
  const initialZone = searchParams.get('zone') ?? 'all'
  const [zoneFilter, setZoneFilter] = useState(initialZone)
  const [priorityFilter, setPriorityFilter] = useState('all')
  const [actionFilter, setActionFilter] = useState('all')
  const shortlist = useShortlist(plannerNamespaceKey(analysis))
  const [drawerOpen, setDrawerOpen] = useState(false)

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
        if (b.zone.priority_score !== a.zone.priority_score) {
          return b.zone.priority_score - a.zone.priority_score
        }
        const priorityDelta = PRIORITY_ORDER[a.priority] - PRIORITY_ORDER[b.priority]
        if (priorityDelta !== 0) return priorityDelta
        return a.rank - b.rank
      })
  }, [items, zoneFilter, priorityFilter, actionFilter])

  const groups = useMemo(() => {
    const byZone = new Map()
    for (const item of filtered) {
      if (!byZone.has(item.zone.id)) byZone.set(item.zone.id, { zone: item.zone, items: [] })
      byZone.get(item.zone.id).items.push(item)
    }
    return [...byZone.values()]
  }, [filtered])

  const complexityNote = useMemo(() => {
    const unestimated = items.filter((item) => !item.implementation_complexity).length
    if (!unestimated) return null
    return unestimated === items.length
      ? 'Implementation complexity, cost and cooling effect are not estimated for any action. Each row lists what has to be assessed first.'
      : `Implementation complexity is not estimated for ${unestimated} of ${items.length} actions.`
  }, [items])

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
      data_mode: analysis.data_mode,
      scientific_metadata: analysis.scientific_metadata ?? null,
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
    return <ErrorState message={error} onRetry={() => refresh()} retrying={status === 'loading'} />
  }
  if (!analysis) return <LoadingState />

  const planActions = (
    <div className="flex flex-wrap gap-2">
      <button type="button" onClick={exportPlan} disabled={shortlisted.length === 0} className="btn btn-primary btn-sm flex-1">
        <Download size={15} aria-hidden="true" />
        Export plan (JSON)
      </button>
      <button type="button" onClick={shortlist.clear} disabled={shortlisted.length === 0} className="btn btn-secondary btn-sm">
        <Trash2 size={15} aria-hidden="true" />
        Clear
      </button>
      {shortlisted.length === 0 && (
        <p className="w-full text-xs text-ink-3">Add at least one action to export a plan.</p>
      )}
    </div>
  )

  const planBody =
    shortlisted.length === 0 ? (
      <p className="py-6 text-sm leading-relaxed text-ink-3">
        Nothing shortlisted yet. Use <span className="font-medium text-ink-2">Add to plan</span> on an action to
        keep it here. The plan is saved in this browser only.
      </p>
    ) : (
      <PlanList items={shortlisted} onRemove={shortlist.toggle} />
    )

  return (
    <div className="page-shell">
      <header className="max-w-[64ch]">
        <p className="kicker">
          <span className="h-1.5 w-1.5 rounded-full bg-cool" aria-hidden="true" />
          Cooling planner · {analysis.city}
        </p>
        <h1 className="display-lg mt-3">From evidence to a shortlist</h1>
        <p className="mt-3 text-[15px] leading-relaxed text-ink-2">
          Every action below was triggered by a zone&rsquo;s own readings. Filter the queue, add the actions worth
          a site survey to your plan, then export the plan with its evidence for review.
        </p>
      </header>

      <dl className="num mt-8 flex flex-wrap gap-x-10 gap-y-3 border-y border-line py-4 text-sm">
        <div><dt className="font-sans text-ink-3">Candidate actions</dt><dd className="mt-0.5 text-2xl text-ink">{items.length}</dd></div>
        <div><dt className="font-sans text-ink-3">High priority</dt><dd className="mt-0.5 text-2xl text-ink">{highPriorityCount}</dd></div>
        <div><dt className="font-sans text-ink-3">Zones with actions</dt><dd className="mt-0.5 text-2xl text-ink">{zonesWithActions}</dd></div>
        <div><dt className="font-sans text-ink-3">In your plan</dt><dd className="mt-0.5 text-2xl text-ink">{shortlisted.length}</dd></div>
      </dl>

      <div className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1fr)_360px]">
        <section aria-labelledby="queue-title" className="min-w-0">
          <div className="plate grid gap-4 p-4 sm:grid-cols-2 xl:grid-cols-[1fr_1fr_auto] xl:items-end">
            <Select
              id="zone-filter"
              label="Zone"
              value={zoneFilter}
              onChange={(event) => {
                const value = event.target.value
                setZoneFilter(value)
                const params = new URLSearchParams(searchParams)
                if (value === 'all') params.delete('zone')
                else params.set('zone', value)
                setSearchParams(params, { replace: true })
              }}
            >
              <option value="all">All zones</option>
              {analysis.zones.map((zone) => (
                <option key={zone.id} value={zone.id}>
                  {shortZoneName(zone.name)} ({zone.priority_score})
                </option>
              ))}
            </Select>
            <Select id="action-filter" label="Action type" value={actionFilter} onChange={(event) => setActionFilter(event.target.value)}>
              <option value="all">All action types</option>
              {actions.map((action) => (
                <option key={action.id} value={action.id}>
                  {action.label}
                </option>
              ))}
            </Select>
            <div className="sm:col-span-2 xl:col-span-1">
              <p className="mb-1.5 text-[13px] font-medium text-ink-2" id="priority-filter-label">Action priority</p>
              <Segmented items={PRIORITY_FILTERS} value={priorityFilter} onValueChange={setPriorityFilter} ariaLabel="Filter by action priority" size="sm" />
            </div>
          </div>

          <div className="mt-6 flex flex-wrap items-baseline justify-between gap-2">
            <h2 id="queue-title" className="text-xl font-semibold">Action queue</h2>
            <p className="text-sm text-ink-3" aria-live="polite">
              {filtered.length} of {items.length} actions · hottest zones first, then action priority
            </p>
          </div>
          {complexityNote && <p className="mt-2 max-w-[70ch] text-sm leading-relaxed text-ink-3">{complexityNote}</p>}

          {filtered.length === 0 ? (
            <EmptyState
              className="mt-4"
              title="No actions match these filters"
              description="Try a different zone or action type, or reset the filters to see the whole queue."
              action={
                <button type="button" onClick={resetFilters} className="btn btn-secondary btn-sm">
                  Reset filters
                </button>
              }
            />
          ) : (
            <ol className="mt-4 space-y-5">
              {groups.map((group) => (
                <ZoneGroup key={group.zone.id} zone={group.zone} items={group.items} shortlist={shortlist} />
              ))}
            </ol>
          )}
        </section>

        <aside aria-labelledby="plan-title" className="hidden lg:block">
          <div className="plate-raised sticky top-24 p-5">
            <div className="flex items-baseline justify-between gap-3">
              <h2 id="plan-title" className="text-lg font-semibold">Working plan</h2>
              <span className="num text-sm text-ink-3">{shortlisted.length} actions</span>
            </div>
            <div className="scroll-thin mt-2 max-h-[46vh] overflow-y-auto" data-lenis-prevent>{planBody}</div>
            <div className="mt-4 border-t border-line-soft pt-4">{planActions}</div>
            <p className="mt-3 text-xs leading-relaxed text-ink-3">
              The export lists each action with its zone, readings and evidence. Costs and cooling effects are not
              included because they are not estimated.
            </p>
          </div>
        </aside>
      </div>

      <section aria-label="What this planner does and does not do" className="mt-16 grid gap-8 border-t border-line pt-8 md:grid-cols-3">
        <div>
          <h2 className="text-base font-semibold">Grounded</h2>
          <p className="mt-2 text-sm leading-relaxed text-ink-2">
            Each action is triggered by the zone&rsquo;s LST, NDVI, NDBI, vegetation and built-up readings.
          </p>
        </div>
        <div>
          <h2 className="text-base font-semibold">Not estimated</h2>
          <p className="mt-2 text-sm leading-relaxed text-ink-2">
            Costs, temperature reductions, land availability and timelines are left out on purpose.
          </p>
        </div>
        <div>
          <h2 className="text-base font-semibold">Next step</h2>
          <p className="mt-2 text-sm leading-relaxed text-ink-2">
            Review the exported plan with local planners, field surveys and the people who live there.
          </p>
        </div>
      </section>
      <p className="num mt-8 text-xs text-ink-3">
        Source analysis {analysis.analysis_id} · {formatDateTime(analysis.generated_at)} · {analysis.zones?.[0]?.is_synthetic === false || analysis.data_mode === 'live' ? `observed satellite data — ${analysis.data_source}` : 'synthetic demo data'}
      </p>

      <div className="fixed inset-x-3 bottom-3 z-40 lg:hidden">
        <GlassButton
          tone="ink"
          onClick={() => setDrawerOpen(true)}
          className="w-full justify-between"
          aria-haspopup="dialog"
        >
          <span className="flex items-center gap-2">
            <ListChecks size={16} aria-hidden="true" />
            Working plan
          </span>
          <span className="num">{shortlisted.length} in plan</span>
        </GlassButton>
      </div>

      <Drawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        title="Working plan"
        description={`${shortlisted.length} actions, saved in this browser`}
        footer={planActions}
        always
      >
        {planBody}
      </Drawer>
    </div>
  )
}
