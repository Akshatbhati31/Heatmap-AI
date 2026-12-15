import {
  ArrowRight,
  ArrowUpRight,
  Sparkles,
  Thermometer,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import MetricGrid from '../analysis/MetricGrid'
import PriorityBadge from '../ui/PriorityBadge'
import { cn } from '../../utils/cn'
import { formatPercent, formatTemp, shortZoneName } from '../../utils/format'
import { getActionPriorityMeta, getPriorityMeta } from '../../utils/priority'

const SEVERITY_STYLES = {
  high: { dot: 'bg-rose-400', text: 'text-rose-300' },
  moderate: { dot: 'bg-amber-300', text: 'text-amber-200' },
  low: { dot: 'bg-emerald-400', text: 'text-emerald-300' },
}

export default function ZoneDetailPanel({ zone }) {
  const meta = getPriorityMeta(zone.priority_level)

  return (
    <div className="grid gap-6 lg:grid-cols-[1.12fr_.88fr]">
      <div className="min-w-0">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="eyebrow">Selected zone</span>
              <PriorityBadge level={zone.priority_level} />
            </div>
            <h3 className="mt-2 text-xl font-semibold">{zone.name}</h3>
            <p className="mt-1 font-mono text-[9px] uppercase tracking-[0.14em] text-slate-600">
              {zone.id} · {zone.data_quality} · {zone.is_synthetic ? 'synthetic' : 'observed'}
            </p>
          </div>

          <div className="flex items-center gap-3">
            <div
              className="priority-ring h-16 w-16 shrink-0"
              style={{ '--score': zone.priority_score, '--ring-color': meta.ringColor }}
            >
              <div className="text-center">
                <p className="font-display text-lg font-semibold leading-none text-white">
                  {zone.priority_score}
                </p>
                <p className="mt-1 font-mono text-[7px] uppercase tracking-[0.1em] text-slate-600">
                  / 100
                </p>
              </div>
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <Thermometer size={13} className="text-thermal-300" />
                <p className="font-display text-lg font-semibold text-slate-100">
                  {formatTemp(zone.metrics.land_surface_temp_c)}
                </p>
              </div>
              <p className="mt-0.5 text-[10px] text-slate-500">Land surface · not air temp</p>
            </div>
          </div>
        </div>

        <MetricGrid metrics={zone.metrics} compact className="mt-5" />

        <div className="mt-5">
          <div className="flex items-center justify-between gap-3">
            <p className="data-label">Heat drivers</p>
            <span className="font-mono text-[8px] uppercase tracking-[0.12em] text-slate-700">
              Threshold evidence
            </span>
          </div>
          <div className="mt-2.5 space-y-2">
            {zone.drivers.slice(0, 3).map((driver) => {
              const severity = SEVERITY_STYLES[driver.severity] ?? SEVERITY_STYLES.low
              return (
                <div
                  key={driver.key}
                  className="flex items-start gap-2.5 rounded-lg border border-white/[0.05] bg-white/[0.018] px-3 py-2.5"
                >
                  <span className={cn('mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full', severity.dot)} />
                  <div className="min-w-0">
                    <p className="text-[11px] font-medium text-slate-300">{driver.label}</p>
                    <p className="mt-0.5 line-clamp-2 text-[10px] leading-relaxed text-slate-500">
                      {driver.detail}
                    </p>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      </div>

      <div className="flex min-w-0 flex-col">
        <div className="border-gradient rounded-xl p-4">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sparkles size={13} className="text-frost-300" />
              <p className="font-mono text-[9px] uppercase tracking-[0.14em] text-slate-400">
                {zone.insight_source === 'gemini' ? 'Gemini insight' : 'Deterministic explanation'}
              </p>
            </div>
            <span className="chip">
              {zone.insight_source === 'gemini' ? 'Cloud AI' : 'Local'}
            </span>
          </div>
          <p className="mt-3 text-[11px] leading-relaxed text-slate-400">
            {zone.ai_insight}
          </p>
        </div>

        <div className="mt-5">
          <div className="flex items-center justify-between gap-3">
            <p className="data-label">Top candidate actions</p>
            <span className="font-mono text-[8px] uppercase tracking-[0.12em] text-slate-700">
              Not costed
            </span>
          </div>
          <div className="mt-2.5 space-y-2">
            {zone.recommendations.slice(0, 2).map((item) => {
              const actionMeta = getActionPriorityMeta(item.priority)
              return (
                <div
                  key={item.id}
                  className="rounded-lg border border-white/[0.06] bg-white/[0.018] px-3 py-2.5"
                >
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[8px] text-slate-700">
                      {String(item.rank).padStart(2, '0')}
                    </span>
                    <p className="flex-1 text-[11px] font-medium text-slate-300">
                      {item.action}
                    </p>
                    <span
                      className={cn(
                        'rounded-full border px-1.5 py-0.5 font-mono text-[7px] uppercase tracking-[0.1em]',
                        actionMeta.bg,
                        actionMeta.border,
                        actionMeta.text,
                      )}
                    >
                      {item.priority}
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-[10px] leading-relaxed text-slate-500">
                    {item.reason}
                  </p>
                </div>
              )
            })}
          </div>
        </div>

        <div className="mt-auto flex flex-wrap gap-2 pt-5">
          <Link to={`/analysis/${zone.id}`} className="btn-secondary flex-1 px-3 py-2.5 text-xs">
            Open full dossier
            <ArrowUpRight size={13} />
          </Link>
          <Link
            to={`/planner?zone=${zone.id}`}
            className="btn-ghost flex-1 border border-emerald-300/15 bg-emerald-400/[0.04] px-3 py-2.5 text-xs text-emerald-200 hover:border-emerald-300/30 hover:bg-emerald-400/[0.08]"
          >
            Plan actions
            <ArrowRight size={13} />
          </Link>
        </div>

        <div className="mt-4 grid grid-cols-2 gap-2 border-t border-white/[0.05] pt-3">
          <div>
            <p className="data-label">Vegetation</p>
            <p className="mt-0.5 text-[11px] text-emerald-300">
              {formatPercent(zone.metrics.vegetation_pct)}
            </p>
          </div>
          <div>
            <p className="data-label">Built-up</p>
            <p className="mt-0.5 text-[11px] text-frost-300">
              {formatPercent(zone.metrics.built_up_pct)}
            </p>
          </div>
        </div>
        <p className="mt-3 font-mono text-[8px] uppercase tracking-[0.1em] text-slate-700">
          {shortZoneName(zone.name)} · {zone.data_source}
        </p>
      </div>
    </div>
  )
}
