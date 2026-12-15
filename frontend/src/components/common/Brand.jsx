import { Link } from 'react-router-dom'
import mark from '../../assets/brand-mark.svg'
import { cn } from '../../utils/cn'

export default function Brand({ className, compact = false }) {
  return (
    <Link
      to="/"
      className={cn(
        'group inline-flex items-center gap-3 rounded-lg outline-none',
        className,
      )}
    >
      <span className="relative grid h-10 w-10 shrink-0 place-items-center">
        <img src={mark} alt="" className="h-9 w-9" />
        <span className="absolute inset-0 rounded-full bg-frost-400/10 blur-xl transition group-hover:bg-thermal-500/20" />
      </span>
      <span className="flex flex-col leading-none">
        <span className="font-display text-[15px] font-semibold tracking-[0.09em] text-slate-50">
          HEATMAP <span className="text-thermal-500">AI</span>
        </span>
        {!compact && (
          <span className="mt-1 font-mono text-[8px] uppercase tracking-[0.22em] text-slate-500">
            Urban heat intelligence
          </span>
        )}
      </span>
    </Link>
  )
}
