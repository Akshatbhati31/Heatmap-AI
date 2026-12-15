import { useMemo, useState } from 'react'
import { ChevronRight, Filter } from 'lucide-react'
import PriorityBadge from '../ui/PriorityBadge'
import { cn } from '../../utils/cn'
import { formatPercent, formatTemp, shortZoneName } from '../../utils/format'
import { getPriorityMeta } from '../../utils/priority'

const FILTERS = [
  { key: 'all', label: 'All' },
  { key: 'critical', label: 'Critical' },
  { key: 'high', label: 'High' },
  { key: 'moderate', label: 'Moderate' },
]

export default function ZoneRanking({ zones, selectedId, onSelect }) {
  const [filter, setFilter] = useState('all')

  const counts = useMemo(() => {
    return zones.reduce(
      (acc, zone) => {
        acc[zone.priority_level] = (acc[zone.priority_level] ?? 0) + 1
        return acc
      },
      { critical: 0, high: 0, moderate: 0, low: 0 },
    )
  }, [zones])

  const filtered = useMemo(() => {
    const sorted = [...zones].sort((a, b) => b.priority_score - a.priority_score)
    return filter === 'all' ? sorted : sorted.filter((zone) => zone.priority_level === filter)
  }, [zones, filter])

  return (
    <div className="flex h-full min-h-[520px] flex-col">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Filter size={13} className="text-frost-300" />
            <h3 className="text-sm font-semibold">Zone priority ranking</h3>
          </div>
          <p className="mt-1 text-[11px] text-slate-500">
            Click a zone to inspect its evidence.
          </p>
        </div>
        <span className="chip shrink-0">{zones.length} zones</span>
      </div>

      <div className="mt-4 flex flex-wrap gap-1.5">
        {FILTERS.map((item) => {
          const active = filter === item.key
          const count = item.key === 'all' ? zones.length : counts[item.key] ?? 0
          return (
            <button
              key={item.key}
              type="button"
              onClick={() => setFilter(item.key)}
              aria-pressed={active}
              className={cn(
                'rounded-md border px-2 py-1 font-mono text-[9px] uppercase tracking-[0.08em] transition',
                active
                  ? 'border-frost-300/30 bg-frost-400/[0.08] text-frost-200'
                  : 'border-white/[0.06] bg-white/[0.02] text-slate-500 hover:border-white/[0.12] hover:text-slate-300',
              )}
            >
              {item.label}
              <span className={cn('ml-1.5', active ? 'text-frost-300/70' : 'text-slate-700')}>
                {count}
              </span>
            </button>
          )
        })}
      </div>

      <div className="ranking-scroll mt-4 flex-1 space-y-1.5 overflow-y-auto pr-1">
        {filtered.map((zone, index) => {
          const meta = getPriorityMeta(zone.priority_level)
          const selected = zone.id === selectedId
          return (
            <button
              key={zone.id}
              type="button"
              onClick={() => onSelect(zone.id)}
              aria-pressed={selected}
              className={cn(
                'group w-full rounded-xl border px-3 py-3 text-left transition duration-300',
                selected
                  ? 'border-frost-300/25 bg-frost-400/[0.055]'
                  : 'border-transparent hover:border-white/[0.08] hover:bg-white/[0.025]',
              )}
            >
              <div className="flex items-start gap-3">
                <span
                  className={cn(
                    'mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-md border font-mono text-[9px]',
                    selected
                      ? 'border-frost-300/25 bg-frost-400/10 text-frost-200'
                      : 'border-white/[0.07] bg-white/[0.025] text-slate-600',
                  )}
                >
                  {String(index + 1).padStart(2, '0')}
                </span>

                <div className="min-w-0 flex-1">
                  <div className="flex items-start justify-between gap-3">
                    <p className="truncate text-[13px] font-medium text-slate-200">
                      {shortZoneName(zone.name)}
                    </p>
                    <span className="shrink-0 font-mono text-[10px] text-thermal-300">
                      {formatTemp(zone.metrics.land_surface_temp_c)}
                    </span>
                  </div>

                  <div className="mt-1.5 flex flex-wrap items-center gap-2">
                    <PriorityBadge level={zone.priority_level} />
                    <span className="font-mono text-[9px] text-slate-600">
                      veg {formatPercent(zone.metrics.vegetation_pct)}
                    </span>
                    <span className="font-mono text-[9px] text-slate-700">·</span>
                    <span className="font-mono text-[9px] text-slate-600">
                      built {formatPercent(zone.metrics.built_up_pct)}
                    </span>
                  </div>

                  <div className="mt-2.5 flex items-center gap-2">
                    <div className="h-1 flex-1 overflow-hidden rounded-full bg-white/[0.05]">
                      <div
                        className="h-full rounded-full transition-all duration-500"
                        style={{
                          width: `${zone.priority_score}%`,
                          backgroundColor: meta.mapColor,
                          opacity: 0.8,
                        }}
                      />
                    </div>
                    <span className="w-10 text-right font-mono text-[9px] text-slate-500">
                      {zone.priority_score}/100
                    </span>
                  </div>
                </div>

                <ChevronRight
                  size={14}
                  className={cn(
                    'mt-1 shrink-0 transition',
                    selected
                      ? 'text-frost-300'
                      : 'text-slate-700 group-hover:translate-x-0.5 group-hover:text-slate-400',
                  )}
                />
              </div>
            </button>
          )
        })}

        {filtered.length === 0 && (
          <div className="rounded-xl border border-dashed border-white/[0.08] px-4 py-8 text-center text-xs text-slate-500">
            No zones match this priority filter.
          </div>
        )}
      </div>

      <div className="mt-3 flex items-center justify-between border-t border-white/[0.05] pt-3 font-mono text-[8px] uppercase tracking-[0.12em] text-slate-700">
        <span>Sorted by priority score</span>
        <span>Demo grid</span>
      </div>
    </div>
  )
}
