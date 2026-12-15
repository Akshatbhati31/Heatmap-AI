import { cn } from '../../utils/cn'
import { getPriorityMeta } from '../../utils/priority'

/** Priority level as swatch + text. Colour never carries meaning alone. */
export default function PriorityBadge({ level, className, size = 'md' }) {
  const meta = getPriorityMeta(level)
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 font-medium',
        size === 'sm' ? 'text-xs' : 'text-[13px]',
        meta.text,
        className,
      )}
    >
      <span className={cn('h-2.5 w-2.5 rounded-[3px]', meta.dot)} aria-hidden="true" />
      {meta.label}
    </span>
  )
}
