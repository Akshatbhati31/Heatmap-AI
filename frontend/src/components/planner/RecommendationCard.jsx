import { Link } from 'react-router-dom'
import { actionIcon } from '../common/actionIcons'
import { cn } from '../../utils/cn'
import { formatTemp, shortZoneName } from '../../utils/format'
import { getActionPriorityMeta, getPriorityMeta } from '../../utils/priority'

function PriorityBars({ level }) {
  const meta = getActionPriorityMeta(level)
  return (
    <span className={cn('inline-flex items-center gap-1.5 text-xs font-medium', meta.text)}>
      <span className="flex items-end gap-[2px]" aria-hidden="true">
        {[1, 2, 3].map((i) => (
          <span
            key={i}
            className={cn('w-[3px] rounded-[1px]', i <= meta.bars ? meta.dot : 'bg-plaster-3')}
            style={{ height: 5 + i * 2 }}
          />
        ))}
      </span>
      {meta.label}
    </span>
  )
}

/**
 * One candidate cooling action with the evidence that triggered it.
 * Complexity is shown exactly as the API returns it (currently null with a
 * note), never estimated client-side.
 */
export default function RecommendationCard({ item, zone, footer = null, highlighted = false, headingLevel = 3, className }) {
  const Icon = actionIcon(item.id)
  const Heading = `h${headingLevel}`

  return (
    <article
      className={cn(
        'plate flex flex-col p-5 transition-colors',
        highlighted && 'border-cool bg-[#F1F7F5] ring-1 ring-cool',
        className,
      )}
    >
      <div className="flex items-start gap-3.5">
        <span className={cn('grid h-10 w-10 shrink-0 place-items-center rounded-full', highlighted ? 'bg-cool text-paper' : 'bg-plaster-2 text-cool')}>
          <Icon size={18} aria-hidden="true" />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <span className="num text-xs text-ink-3">#{item.rank} in zone</span>
            <PriorityBars level={item.priority} />
          </div>
          <Heading className="mt-1 text-[17px] font-semibold leading-snug text-ink">{item.action}</Heading>
          {zone && (
            <Link
              to={`/analysis/${zone.id}`}
              className="mt-1 inline-flex min-h-[28px] items-center gap-1.5 text-[13px] text-ink-2 hover:text-ink hover:underline"
            >
              <span className="h-2 w-2 rounded-[2px]" style={{ background: getPriorityMeta(zone.priority_level).mapColor }} aria-hidden="true" />
              {shortZoneName(zone.name)}
              <span className="num text-ink-3">
                · {zone.priority_score}/100 · {formatTemp(zone.metrics.land_surface_temp_c)}
              </span>
            </Link>
          )}
        </div>
      </div>

      <p className="mt-3 text-[15px] leading-relaxed text-ink-2">{item.reason}</p>

      {item.evidence?.length > 0 && (
        <p className="mt-3">
          <span className="sr-only">Evidence: </span>
          {item.evidence.map((evidence) => (
            <span key={evidence} className="num mb-1 mr-1.5 inline-block rounded-md bg-plaster-2 px-2 py-0.5 text-xs text-ink-2">
              {evidence}
            </span>
          ))}
        </p>
      )}

      <p className="mt-3 border-t border-line-soft pt-3 text-xs leading-relaxed text-ink-3">
        <span className="font-medium text-ink-2">Complexity: </span>
        {item.implementation_complexity
          ? `${item.implementation_complexity}. ${item.complexity_note ?? ''}`
          : /not estimated/i.test(item.complexity_note ?? '')
            ? item.complexity_note
            : `Not estimated. ${item.complexity_note ?? ''}`}
      </p>

      {footer && <div className="mt-4">{footer}</div>}
    </article>
  )
}
