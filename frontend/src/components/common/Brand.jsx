import { Link } from 'react-router-dom'
import { cn } from '../../utils/cn'

/** Isotherm mark: three nested contour lines around a hot core. */
export function BrandMark({ className, style, tone = 'ink' }) {
  const stroke = tone === 'night' ? '#E6ECEA' : '#11181B'
  return (
    <svg viewBox="0 0 32 32" className={cn('h-8 w-8', className)} style={style} aria-hidden="true">
      <path
        d="M16 3.5c7.6 0 12.5 4.6 12.5 11.6 0 8-5.7 13.4-12.9 13.4C8.4 28.5 3.5 23.6 3.5 16.6 3.5 8.7 8.8 3.5 16 3.5Z"
        fill="none"
        stroke={stroke}
        strokeWidth="1.6"
      />
      <path
        d="M16.4 8.6c4.4 0 7.4 2.9 7.4 7 0 4.6-3.3 7.8-7.6 7.8-4.2 0-7.1-2.9-7.1-7 0-4.6 3.1-7.8 7.3-7.8Z"
        fill="none"
        stroke={stroke}
        strokeWidth="1.6"
      />
      <circle cx="16.7" cy="15.9" r="3.1" fill="#C8401F" />
    </svg>
  )
}

export default function Brand({ tone = 'ink', className }) {
  return (
    <Link
      to="/"
      aria-label="Heatmap AI home"
      className={cn('inline-flex items-center gap-2.5 rounded-md', className)}
    >
      <BrandMark tone={tone} className="h-7 w-7" />
      <span
        className={cn(
          'font-display text-[15px] font-semibold tracking-[-0.01em]',
          tone === 'night' ? 'text-night-text' : 'text-ink',
        )}
        style={{ fontStretch: '112%' }}
      >
        Heatmap<span className={tone === 'night' ? 'text-[#F07A55]' : 'text-[#A8341A]'}> AI</span>
      </span>
    </Link>
  )
}
