import {
  Building2,
  Droplets,
  Footprints,
  Info,
  Leaf,
  Route,
  Sparkles,
  Sun,
  TreePine,
  Trees,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { cn } from '../../utils/cn'
import { formatTemp, shortZoneName } from '../../utils/format'
import { getActionPriorityMeta, getPriorityMeta } from '../../utils/priority'

const ACTION_ICONS = {
  tree_plantation: TreePine,
  urban_parks: Trees,
  green_roofs: Building2,
  cool_roofs: Sun,
  reflective_roads: Route,
  shaded_corridors: Footprints,
  permeable_surfaces: Droplets,
  preserve_canopy: Leaf,
}

export default function RecommendationCard({
  item,
  zone,
  dense = false,
  footer = null,
  highlighted = false,
  className,
}) {
  const actionMeta = getActionPriorityMeta(item.priority)
  const Icon = ACTION_ICONS[item.id] ?? Sparkles

  return (
    <div
      className={cn(
        'rounded-xl border bg-white/[0.018] transition',
        highlighted
          ? 'border-frost-300/25 bg-frost-400/[0.04]'
          : 'border-white/[0.07] hover:border-white/[0.12]',
        dense ? 'p-3.5' : 'p-4 sm:p-5',
        className,
      )}
    >
      <div className="flex items-start gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg border border-white/[0.08] bg-white/[0.035] text-slate-300">
          <Icon size={15} strokeWidth={1.7} />
        </span>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-600">
              Action {String(item.rank).padStart(2, '0')}
            </span>
            <span
              className={cn(
                'rounded-full border px-2 py-0.5 font-mono text-[8px] uppercase tracking-[0.12em]',
                actionMeta.bg,
                actionMeta.border,
                actionMeta.text,
              )}
            >
              {actionMeta.label}
            </span>
          </div>
          <h3 className={cn('mt-1.5 font-semibold text-slate-100', dense ? 'text-sm' : 'text-[15px]')}>
            {item.action}
          </h3>
          {zone && (
            <Link
              to={`/analysis/${zone.id}`}
              className="mt-1 inline-flex items-center gap-1.5 text-[10px] text-slate-500 transition hover:text-frost-300"
            >
              <span
                className={cn(
                  'h-1.5 w-1.5 rounded-full',
                  getPriorityMeta(zone.priority_level).dot,
                )}
              />
              {shortZoneName(zone.name)}
              <span className="text-slate-700">·</span>
              <span>score {zone.priority_score}</span>
            </Link>
          )}
        </div>

        {zone && (
          <span className="hidden shrink-0 font-mono text-[10px] text-slate-600 sm:block">
            {formatTemp(zone.metrics.land_surface_temp_c)}
          </span>
        )}
      </div>

      <p className={cn('mt-3 leading-relaxed text-slate-400', dense ? 'text-[11px]' : 'text-xs')}>
        {item.reason}
      </p>

      {item.evidence?.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {item.evidence.map((evidence) => (
            <span
              key={evidence}
              className="rounded-md border border-white/[0.06] bg-ink-950/50 px-2 py-1 font-mono text-[9px] text-slate-500"
            >
              {evidence}
            </span>
          ))}
        </div>
      )}

      <div className="mt-3 flex items-start gap-2 rounded-lg border border-white/[0.05] bg-ink-950/35 px-2.5 py-2">
        <Info size={11} className="mt-0.5 shrink-0 text-slate-600" />
        <p className="text-[10px] leading-relaxed text-slate-500">
          <span className="text-slate-400">Complexity:</span>{' '}
          {item.implementation_complexity
            ? item.implementation_complexity
            : 'not estimated'}{' '}
          — {item.complexity_note}
        </p>
      </div>

      {footer && <div className="mt-3">{footer}</div>}
    </div>
  )
}
