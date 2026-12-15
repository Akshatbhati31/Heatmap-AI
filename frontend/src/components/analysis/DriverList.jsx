import { cn } from '../../utils/cn'
import { getSeverityMeta } from '../../utils/priority'

function Severity({ level }) {
  const meta = getSeverityMeta(level)
  return (
    <span className={cn('inline-flex items-center gap-1.5 text-xs font-medium', meta.text)}>
      <span className="flex gap-[2px]" aria-hidden="true">
        {[1, 2, 3].map((i) => (
          <span key={i} className={cn('h-2.5 w-[3px] rounded-[1px]', i <= meta.bars ? meta.dot : 'bg-plaster-3')} />
        ))}
      </span>
      {meta.label}
    </span>
  )
}

/** Threshold-based heat drivers with the evidence strings the API returned. */
export default function DriverList({ drivers = [], limit, showEvidence = true, className }) {
  const items = limit ? drivers.slice(0, limit) : drivers
  if (!items.length) {
    return <p className={cn('text-sm text-ink-3', className)}>No driver crossed a screening threshold.</p>
  }
  return (
    <ol className={cn('divide-y divide-line-soft', className)}>
      {items.map((driver) => (
        <li key={driver.key} className="py-3 first:pt-0 last:pb-0">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <p className="text-[15px] font-medium text-ink">{driver.label}</p>
            <Severity level={driver.severity} />
          </div>
          <p className="mt-1 text-sm leading-relaxed text-ink-2">{driver.detail}</p>
          {showEvidence && driver.evidence?.length > 0 && (
            <p className="num mt-1.5 text-xs text-ink-3">{driver.evidence.join('  ·  ')}</p>
          )}
        </li>
      ))}
    </ol>
  )
}
