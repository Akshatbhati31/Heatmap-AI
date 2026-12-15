import AnimatedValue from '../common/AnimatedValue'
import GlassCard from './GlassCard'
import { cn } from '../../utils/cn'

const ACCENTS = {
  thermal: {
    icon: 'border-thermal-400/20 bg-thermal-500/10 text-thermal-300',
    line: 'from-thermal-500/70',
  },
  rose: {
    icon: 'border-rose-400/20 bg-rose-500/10 text-rose-300',
    line: 'from-rose-500/70',
  },
  frost: {
    icon: 'border-frost-300/20 bg-frost-400/10 text-frost-300',
    line: 'from-frost-400/70',
  },
  emerald: {
    icon: 'border-emerald-300/20 bg-emerald-400/10 text-emerald-300',
    line: 'from-emerald-400/70',
  },
  amber: {
    icon: 'border-amber-300/20 bg-amber-400/10 text-amber-200',
    line: 'from-amber-400/70',
  },
}

export default function MetricCard({
  label,
  value,
  unit,
  decimals = 0,
  hint,
  icon: Icon,
  accent = 'frost',
  displayValue,
  className,
}) {
  const style = ACCENTS[accent] ?? ACCENTS.frost

  return (
    <GlassCard className={cn('group p-5', className)}>
      <div className="flex items-start justify-between gap-3">
        <span className="data-label leading-relaxed">{label}</span>
        {Icon && (
          <span
            className={cn(
              'grid h-8 w-8 shrink-0 place-items-center rounded-lg border',
              style.icon,
            )}
          >
            <Icon size={15} strokeWidth={1.7} />
          </span>
        )}
      </div>

      <div className="mt-5 flex items-baseline gap-1.5">
        <span className="metric-value">
          {displayValue ?? <AnimatedValue value={value} decimals={decimals} />}
        </span>
        {unit && (
          <span className="font-mono text-xs text-slate-500">{unit}</span>
        )}
      </div>

      {hint && (
        <p className="mt-2 text-[11px] leading-relaxed text-slate-500">{hint}</p>
      )}

      <div className="absolute inset-x-5 bottom-0 h-px bg-white/[0.04]">
        <div
          className={cn(
            'h-px w-12 bg-gradient-to-r to-transparent transition-all duration-500 group-hover:w-20',
            style.line,
          )}
        />
      </div>
    </GlassCard>
  )
}
