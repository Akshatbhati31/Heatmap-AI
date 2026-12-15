import { ArrowRight, ArrowUpRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import MetricScales from '../analysis/MetricScales'
import DriverList from '../analysis/DriverList'
import InsightNote from '../analysis/InsightNote'
import ScoreComposition from '../analysis/ScoreComposition'
import ScoreDial from '../ui/ScoreDial'
import PriorityBadge from '../ui/PriorityBadge'
import { actionIcon } from '../common/actionIcons'
import { cn } from '../../utils/cn'
import { getActionPriorityMeta } from '../../utils/priority'

function Heading({ children, note }) {
  return (
    <div className="mb-3 flex items-baseline justify-between gap-3">
      <h3 className="text-[13px] font-semibold text-ink">{children}</h3>
      {note && <span className="text-xs text-ink-3">{note}</span>}
    </div>
  )
}

/** Inspector for the selected zone: score, readings, drivers, explanation, actions. */
export default function ZoneDetailPanel({ zone, scoringConfig }) {
  return (
    <section aria-labelledby="inspector-title" className="plate">
      <header className="flex flex-wrap items-center gap-x-6 gap-y-4 border-b border-line-soft px-5 py-5 sm:px-6">
        <ScoreDial score={zone.priority_score} level={zone.priority_level} size={88} />
        <div className="min-w-0 flex-1">
          <p className="text-[13px] text-ink-3">Selected zone</p>
          <h2 id="inspector-title" className="display-md mt-1 text-[1.6rem]">{zone.name}</h2>
          <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1">
            <PriorityBadge level={zone.priority_level} />
            <span className="num text-xs text-ink-3">{zone.id}</span>
            {zone.is_synthetic && <span className="tag-synthetic">Synthetic</span>}
          </div>
        </div>
        <div className="flex w-full flex-wrap gap-2 sm:w-auto">
          <Link to={`/analysis/${zone.id}`} className="btn btn-secondary btn-sm flex-1 sm:flex-none">
            Open zone report
            <ArrowUpRight size={15} aria-hidden="true" />
          </Link>
          <Link to={`/planner?zone=${zone.id}`} className="btn btn-primary btn-sm flex-1 sm:flex-none">
            Plan actions
            <ArrowRight size={15} aria-hidden="true" />
          </Link>
        </div>
      </header>

      <div className="grid gap-px bg-line-soft lg:grid-cols-3">
        <div className="bg-paper px-5 py-5 sm:px-6">
          <Heading note="On the published ranges">Readings</Heading>
          <MetricScales metrics={zone.metrics} ranges={scoringConfig?.normalization} dense />
        </div>

        <div className="bg-paper px-5 py-5 sm:px-6">
          <Heading note="Threshold rules, not model attributions">Why it scores high</Heading>
          <DriverList drivers={zone.drivers} limit={3} />
          {scoringConfig && (
            <div className="mt-6 border-t border-line-soft pt-5">
              <Heading note={`${zone.priority_score} points`}>Score composition</Heading>
              <ScoreComposition zone={zone} config={scoringConfig} />
            </div>
          )}
        </div>

        <div className="bg-paper px-5 py-5 sm:px-6">
          <InsightNote text={zone.ai_insight} source={zone.insight_source} />
          <div className="mt-6">
            <Heading note="Not costed or modelled">Candidate actions</Heading>
            <ol className="space-y-2">
              {zone.recommendations.slice(0, 3).map((item) => {
                const Icon = actionIcon(item.id)
                const meta = getActionPriorityMeta(item.priority)
                return (
                  <li key={item.id} className="well flex items-start gap-3 px-3 py-2.5">
                    <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full bg-paper text-cool">
                      <Icon size={15} aria-hidden="true" />
                    </span>
                    <span className="min-w-0">
                      <span className="block text-sm font-medium text-ink">{item.action}</span>
                      <span className={cn('mt-0.5 block text-xs font-medium', meta.text)}>{meta.label}</span>
                    </span>
                  </li>
                )
              })}
            </ol>
            {zone.recommendations.length > 3 && (
              <p className="mt-2 text-xs text-ink-3">
                {zone.recommendations.length - 3} more in the zone report and the planner.
              </p>
            )}
          </div>
        </div>
      </div>
    </section>
  )
}
