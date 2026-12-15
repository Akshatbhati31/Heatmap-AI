import { motion, useReducedMotion } from 'framer-motion'
import { cn } from '../../utils/cn'
import { getPriorityMeta } from '../../utils/priority'

/**
 * Heat-priority score (0-100) as a 270° instrument dial with band ticks at
 * 40, 60 and 75 so the reader sees where the score sits against the bands.
 */
export default function ScoreDial({ score = 0, level, size = 96, tone = 'light', label = 'priority', className }) {
  const reduceMotion = useReducedMotion()
  const meta = getPriorityMeta(level)
  const stroke = size > 80 ? 7 : 5
  const r = (size - stroke) / 2 - 2
  const c = 2 * Math.PI * r
  const arc = c * 0.75
  const value = Math.max(0, Math.min(100, Number(score) || 0))
  const track = tone === 'night' ? '#2C383D' : '#D3D9D7'
  const text = tone === 'night' ? 'text-night-text' : 'text-ink'
  const sub = tone === 'night' ? 'text-night-muted' : 'text-ink-3'

  const tick = (v) => {
    const angle = (135 + (v / 100) * 270) * (Math.PI / 180)
    const r1 = r - stroke / 2 - 2
    const r2 = r + stroke / 2 + 2
    const cx = size / 2
    return {
      x1: cx + Math.cos(angle) * r1,
      y1: cx + Math.sin(angle) * r1,
      x2: cx + Math.cos(angle) * r2,
      y2: cx + Math.sin(angle) * r2,
    }
  }

  return (
    <div
      className={cn('relative shrink-0', className)}
      style={{ width: size, height: size }}
      role="img"
      aria-label={`Heat priority score ${value} of 100, ${meta.label.toLowerCase()}`}
    >
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
        <g transform={`rotate(135 ${size / 2} ${size / 2})`}>
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="none"
            stroke={track}
            strokeWidth={stroke}
            strokeDasharray={`${arc} ${c}`}
            strokeLinecap="butt"
          />
          <motion.circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            fill="none"
            stroke={meta.ringColor}
            strokeWidth={stroke}
            strokeLinecap="butt"
            strokeDasharray={`${arc} ${c}`}
            initial={reduceMotion ? false : { strokeDashoffset: arc }}
            animate={{ strokeDashoffset: arc - (arc * value) / 100 }}
            transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }}
          />
        </g>
        {[40, 60, 75].map((v) => (
          <line key={v} {...tick(v)} stroke={tone === 'night' ? '#E6ECEA' : '#11181B'} strokeWidth="1" opacity="0.55" />
        ))}
      </svg>
      <div className="absolute inset-0 grid place-items-center">
        <div className="text-center leading-none">
          <span className={cn('num font-medium', text, size > 80 ? 'text-[28px]' : 'text-lg')}>{value}</span>
          {size > 64 && <span className={cn('mt-1 block text-[10px]', sub)}>{label}</span>}
        </div>
      </div>
    </div>
  )
}
