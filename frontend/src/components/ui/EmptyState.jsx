import { Inbox } from 'lucide-react'
import GlassCard from './GlassCard'

export default function EmptyState({
  title = 'Nothing to show',
  description,
  action,
  icon: Icon = Inbox,
}) {
  return (
    <GlassCard className="grid place-items-center px-6 py-14 text-center">
      <span className="grid h-12 w-12 place-items-center rounded-2xl border border-white/10 bg-white/[0.03] text-slate-500">
        <Icon size={20} />
      </span>
      <h3 className="mt-4 text-lg font-semibold">{title}</h3>
      {description && (
        <p className="mt-2 max-w-md text-sm leading-relaxed text-slate-500">
          {description}
        </p>
      )}
      {action && <div className="mt-5">{action}</div>}
    </GlassCard>
  )
}
