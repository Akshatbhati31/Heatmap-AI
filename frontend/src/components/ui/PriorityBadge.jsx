import { cn } from '../../utils/cn'
import { getPriorityMeta } from '../../utils/priority'

export default function PriorityBadge({ level, className, showDot = true }) {
  const meta = getPriorityMeta(level)

  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 font-mono text-[10px] font-medium uppercase tracking-[0.12em]',
        meta.bg,
        meta.border,
        meta.text,
        className,
      )}
    >
      {showDot && <span className={cn('h-1.5 w-1.5 rounded-full', meta.dot)} />}
      {meta.label}
    </span>
  )
}
