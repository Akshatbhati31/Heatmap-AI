import { useState } from 'react'
import { ChevronDown } from 'lucide-react'
import ScoreDial from '../ui/ScoreDial'
import PriorityBadge from '../ui/PriorityBadge'
import { cn } from '../../utils/cn'
import { formatDateTime, formatNumber } from '../../utils/format'

function Cell({ label, value, unit, note, className }) {
  return (
    <div className={cn('min-w-0 bg-paper px-5 py-4', className)}>
      <dt className="text-[13px] text-ink-3">{label}</dt>
      <dd className="mt-1.5 flex items-baseline gap-1">
        <span className="num text-[28px] font-medium leading-none text-ink">{value}</span>
        {unit && <span className="num text-sm text-ink-3">{unit}</span>}
      </dd>
      {note && <dd className="mt-1.5 text-xs text-ink-3">{note}</dd>}
    </div>
  )
}

/**
 * City-level instrument strip plus provenance. One plate, ruled cells,
 * numbers in mono: reads like an instrument panel, not a card grid.
 */
import { parseProvenance } from '../../utils/liveAnalysis'

export default function SummaryCards({ analysis }) {
  const provenance = parseProvenance(analysis)
  const { summary } = analysis
  const [open, setOpen] = useState(false)
  const explanations =
    analysis.ai?.status === 'used'
      ? `Gemini${analysis.ai.model ? ` (${analysis.ai.model})` : ''}`
      : analysis.ai?.status === 'fallback'
        ? 'Rule-based (Gemini call failed)'
        : 'Rule-based (Gemini not configured)'

  return (
    <section aria-label="City summary" className="plate overflow-hidden">
      <dl className="grid grid-cols-2 gap-px bg-line-soft sm:grid-cols-3 lg:grid-cols-[repeat(4,minmax(0,1fr))_auto]">
        <Cell label="Zones screened" value={formatNumber(summary.zones_analyzed)} note={provenance.isSynthetic === false ? 'Satellite zones' : 'Demo zones'} />
        <Cell label="Critical hotspots" value={formatNumber(summary.critical_hotspots)} note="Score 75 or above" />
        <Cell
          label="Mean surface temperature"
          value={formatNumber(summary.average_land_surface_temp_c, 1)}
          unit="°C"
          note="Mean of zone means · Land surface, not air"
        />
        <Cell label="Mean vegetation cover" value={formatNumber(summary.average_vegetation_pct, 1)} unit="%" note="Mean of zone means" />
        <div className="col-span-2 grid grid-cols-[auto_1fr] items-center gap-x-4 bg-paper px-5 py-3 lg:col-span-1 lg:pr-8">
          <dt className="col-start-2 row-start-1 self-end text-[13px] text-ink-3">City priority</dt>
          <dd className="col-start-1 row-span-3 row-start-1">
            <ScoreDial score={summary.overall_priority_score} level={summary.overall_priority_level} size={72} label="city" />
          </dd>
          <dd className="col-start-2 mt-1"><PriorityBadge level={summary.overall_priority_level} /></dd>
          <dd className="col-start-2 mt-0.5 self-start text-xs text-ink-3">Mean of zone scores</dd>
        </div>
      </dl>

      <div className="border-t border-line-soft bg-plaster-2/50 px-5 py-2.5">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-[13px]">
          {provenance.isSynthetic === false ? (
            <span>Observed satellite data</span>
          ) : (
            <span className="tag-synthetic">Synthetic demo data</span>
          )}
          <span className="text-ink-2">
            <span className="text-ink-3">Source </span>
            {analysis.data_source}
          </span>
          <span className="text-ink-2">
            <span className="text-ink-3">Generated </span>
            {formatDateTime(analysis.generated_at)}
          </span>
          <span className="text-ink-2">
            <span className="text-ink-3">Explanations </span>
            {explanations}
          </span>
          <button
            type="button"
            onClick={() => setOpen((value) => !value)}
            aria-expanded={open}
            aria-controls="provenance-detail"
            className="ml-auto inline-flex min-h-[36px] items-center gap-1.5 font-medium text-ink hover:underline"
          >
            Provenance and limits
            <ChevronDown size={14} className={cn('transition-transform', open && 'rotate-180')} aria-hidden="true" />
          </button>
        </div>
        {open && (
          <div id="provenance-detail" className="pb-2 pt-3">
            <p className="max-w-[80ch] text-sm leading-relaxed text-ink-2">{analysis.disclaimer}</p>
            <dl className="num mt-3 flex flex-wrap gap-x-6 gap-y-1 text-xs text-ink-3">
              <div><dt className="inline">Mode </dt><dd className="inline text-ink-2">{analysis.data_mode}</dd></div>
              {analysis.test_area?.name && (
                <div><dt className="inline">Area </dt><dd className="inline text-ink-2">{analysis.test_area.name}</dd></div>
              )}
              <div><dt className="inline">Scoring </dt><dd className="inline text-ink-2">{analysis.scoring_config?.method} v{analysis.scoring_config?.version}</dd></div>
              <div><dt className="inline">Analysis </dt><dd className="inline text-ink-2">{analysis.analysis_id}</dd></div>
            </dl>
            {analysis.ai?.message && <p className="mt-2 text-xs text-ink-3">{analysis.ai.message}</p>}
          </div>
        )}
      </div>
    </section>
  )
}
