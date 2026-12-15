import { cn } from '../../utils/cn'

export default function EmptyState({ title = 'Nothing to show', description, action, className }) {
  return (
    <div
      className={cn(
        'flex flex-col items-center rounded-[14px] border border-dashed border-line px-6 py-12 text-center',
        className,
      )}
    >
      <svg viewBox="0 0 48 48" className="h-12 w-12" aria-hidden="true">
        <rect x="6" y="6" width="36" height="36" rx="6" fill="none" stroke="#8A9497" strokeDasharray="4 4" />
        <path d="M17 24h14" stroke="#56636A" strokeWidth="1.5" />
      </svg>
      <h3 className="mt-4 text-lg font-semibold">{title}</h3>
      {description && <p className="mt-1.5 max-w-sm text-sm leading-relaxed text-ink-3">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}
