import { Link } from 'react-router-dom'
import brandMark from '../../assets/brand-mark.svg'

export default function Brand({ compact = false, subtitle }) {
  return (
    <Link
      to="/"
      aria-label="HEATMAP AI home"
      className="group inline-flex items-center gap-2.5 rounded-lg focus-visible:outline-none"
    >
      <span className="relative grid h-8 w-8 place-items-center rounded-[10px] border border-white/10 bg-white/[0.035] transition-colors group-hover:border-thermal-500/40">
        <img src={brandMark} alt="" className="h-4 w-4" />
        <span className="absolute -right-0.5 -top-0.5 h-1.5 w-1.5 rounded-full bg-thermal-500 shadow-[0_0_10px_rgba(255,105,61,0.9)]" />
      </span>
      <span className="leading-none">
        <span className="block font-display text-[13px] font-semibold tracking-[0.16em] text-white">
          HEATMAP <span className="text-thermal-400">AI</span>
        </span>
        {subtitle ? (
          <span className="mt-1 block font-mono text-[8px] uppercase tracking-[0.22em] text-slate-500">
            {subtitle}
          </span>
        ) : !compact ? (
          <span className="mt-1 block font-mono text-[7px] uppercase tracking-[0.3em] text-slate-600">
            Thermal Atlas
          </span>
        ) : null}
      </span>
    </Link>
  )
}
