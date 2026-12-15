import { useMemo, useState } from 'react'
import { cn } from '../../utils/cn'
import { formatTemp, shortZoneName } from '../../utils/format'
import { getPriorityMeta } from '../../utils/priority'

const FILTERS = ['all', 'critical', 'high', 'moderate', 'low']

/** Zones sorted by score. Each row selects the zone on the map and inspector. */
export default function ZoneRanking({ zones, selectedId, onSelect, className }) {
  const [filter, setFilter] = useState('all')

  const counts = useMemo(
    () =>
      zones.reduce(
        (acc, zone) => ({ ...acc, [zone.priority_level]: (acc[zone.priority_level] ?? 0) + 1 }),
        { critical: 0, high: 0, moderate: 0, low: 0 },
      ),
    [zones],
  )

  const sorted = useMemo(() => [...zones].sort((a, b) => b.priority_score - a.priority_score), [zones])
  const rows = filter === 'all' ? sorted : sorted.filter((zone) => zone.priority_level === filter)

  const items = FILTERS.filter((key) => key === 'all' || counts[key] > 0).map((key) => ({
    value: key,
    label: key === 'all' ? 'All' : getPriorityMeta(key).label,
    count: key === 'all' ? zones.length : counts[key],
  }))

  return (
    <section aria-labelledby="ranking-title" className={cn('plate flex min-h-0 flex-col', className)}>
      <header className="border-b border-line-soft px-4 pb-3 pt-4">
        <div className="flex items-baseline justify-between gap-3">
          <h2 id="ranking-title" className="text-base font-semibold">Zones by priority</h2>
          <span className="text-xs text-ink-3">Highest first</span>
        </div>
        <div className="mt-3 flex flex-wrap gap-1.5" role="group" aria-label="Filter zones by priority">
          {items.map((item) => {
            const active = item.value === filter
            return (
              <button
                key={item.value}
                type="button"
                onClick={() => setFilter(item.value)}
                aria-pressed={active}
                className={cn(
                  'inline-flex min-h-[32px] items-center gap-1.5 rounded-full border px-3 text-xs font-medium transition-colors',
                  active ? 'border-ink bg-ink text-paper' : 'border-line bg-paper text-ink-2 hover:border-ink-3 hover:text-ink',
                )}
              >
                {item.value !== 'all' && (
                  <span className="h-2 w-2 rounded-[2px]" style={{ background: getPriorityMeta(item.value).mapColor }} aria-hidden="true" />
                )}
                {item.label}
                <span className={cn('num', active ? 'text-paper/70' : 'text-ink-3')}>{item.count}</span>
              </button>
            )
          })}
        </div>
      </header>

      <ol className="scroll-thin min-h-0 flex-1 overflow-y-auto p-1.5" data-lenis-prevent>
        {rows.map((zone) => {
          const meta = getPriorityMeta(zone.priority_level)
          const selected = zone.id === selectedId
          const rank = sorted.indexOf(zone) + 1
          return (
            <li key={zone.id}>
              <button
                type="button"
                onClick={() => onSelect(zone.id)}
                aria-pressed={selected}
                className={cn(
                  'grid w-full grid-cols-[28px_minmax(0,1fr)_auto] items-center gap-x-3 rounded-[10px] px-2.5 py-2.5 text-left transition-colors',
                  selected ? 'bg-ink text-paper' : 'hover:bg-plaster-2',
                )}
              >
                <span className={cn('num text-xs', selected ? 'text-paper/70' : 'text-ink-3')}>
                  {String(rank).padStart(2, '0')}
                </span>
                <span className="min-w-0">
                  <span className={cn('block truncate text-sm font-medium', selected ? 'text-paper' : 'text-ink')}>
                    {shortZoneName(zone.name)}
                  </span>
                  <span className={cn('mt-0.5 flex items-center gap-2 text-xs', selected ? 'text-paper/75' : 'text-ink-3')}>
                    <span className="h-2 w-2 rounded-[2px]" style={{ background: meta.mapColor }} aria-hidden="true" />
                    {meta.label}
                    <span aria-hidden="true">·</span>
                    <span className="num">{formatTemp(zone.metrics.land_surface_temp_c)}</span>
                  </span>
                </span>
                <span className="flex flex-col items-end gap-1">
                  <span className={cn('num text-lg font-medium leading-none', selected ? 'text-paper' : 'text-ink')}>
                    {zone.priority_score}
                  </span>
                  <span className={cn('h-1 w-12 overflow-hidden rounded-full', selected ? 'bg-paper/20' : 'bg-plaster-3')} aria-hidden="true">
                    <span className="block h-full" style={{ width: `${zone.priority_score}%`, background: meta.mapColor }} />
                  </span>
                </span>
              </button>
            </li>
          )
        })}
      </ol>
    </section>
  )
}
