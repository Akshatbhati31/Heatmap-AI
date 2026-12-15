import { cn } from '../../utils/cn'
import { formatIndex, formatPercent, formatTemp } from '../../utils/format'
import { METRIC_RANGES } from '../../data/methodology'
import { normalise } from '../../utils/scoring'

export const METRICS = [
  { key: 'land_surface_temp_c', symbol: 'LST', label: 'Land-surface temperature', format: formatTemp, unit: '°C' },
  { key: 'ndvi', symbol: 'NDVI', label: 'Vegetation index', format: formatIndex, unit: '' },
  { key: 'ndbi', symbol: 'NDBI', label: 'Built-up index', format: formatIndex, unit: '' },
  { key: 'vegetation_pct', symbol: 'Veg', label: 'Vegetation cover', format: (v) => formatPercent(v, 1), unit: '%' },
  { key: 'built_up_pct', symbol: 'Built', label: 'Built-up cover', format: (v) => formatPercent(v, 1), unit: '%' },
]

// Discrete thermal steps (data colour). Index by normalised heat contribution.
const STEPS = ['#5A8C84', '#8C8A40', '#D6A23A', '#D9622A', '#B42E1C']
export function heatStep(n) {
  if (n === null || n === undefined) return '#8A9497'
  return STEPS[Math.min(STEPS.length - 1, Math.floor(n * STEPS.length))]
}

function rangeLabel(key, value) {
  if (key === 'land_surface_temp_c') return `${value}°`
  if (key === 'ndvi' || key === 'ndbi') return value.toFixed(1)
  return `${value}%`
}

/**
 * Each metric drawn on its published normalisation range (API contract §5).
 * The marker sits at the raw value; its colour is the metric's heat
 * contribution (0 = coolest end, 1 = hottest end of the range).
 */
export default function MetricScales({ metrics, ranges = METRIC_RANGES, dense = false, tone = 'light', className }) {
  const night = tone === 'night'
  return (
    <dl className={cn('divide-y', night ? 'divide-night-line' : 'divide-line-soft', className)}>
      {METRICS.map((metric) => {
        const value = metrics?.[metric.key]
        const range = ranges?.[metric.key]
        const n = normalise(value, range)
        const raw = range && Number.isFinite(Number(value))
          ? Math.min(1, Math.max(0, (Number(value) - range.min) / (range.max - range.min)))
          : null
        const hotRight = range?.direction !== 'lower_is_hotter'
        return (
          <div key={metric.key} className={cn('grid grid-cols-[minmax(0,1fr)_auto] items-baseline gap-x-4', dense ? 'py-2.5' : 'py-3.5')}>
            <dt className={cn('text-sm', night ? 'text-night-muted' : 'text-ink-2')}>
              <span className={cn('num mr-2 text-xs', night ? 'text-night-muted' : 'text-ink-3')}>{metric.symbol}</span>
              {metric.label}
            </dt>
            <dd className={cn('num text-[15px] font-medium', night ? 'text-night-text' : 'text-ink')}>{metric.format(value)}</dd>
            {range && (
              <dd className="col-span-2 mt-2">
                <div className="relative h-[6px]">
                  <div className={cn('absolute inset-0 rounded-full', night ? 'bg-night-3' : 'bg-plaster-3')} />
                  <div
                    className="absolute inset-y-0 w-1/3 rounded-full opacity-25"
                    style={{ [hotRight ? 'right' : 'left']: 0, background: '#D9622A' }}
                    aria-hidden="true"
                  />
                  {raw !== null && (
                    <span
                      className={cn('absolute top-1/2 h-3.5 w-[5px] -translate-x-1/2 -translate-y-1/2 rounded-[2px] ring-2', night ? 'ring-night-2' : 'ring-paper')}
                      style={{ left: `${raw * 100}%`, background: heatStep(n) }}
                      aria-hidden="true"
                    />
                  )}
                </div>
                <div className={cn('num mt-1 flex justify-between text-xs', night ? 'text-night-muted' : 'text-ink-3')}>
                  <span>{rangeLabel(metric.key, range.min)}</span>
                  <span>{hotRight ? 'hotter →' : '← hotter'}</span>
                  <span>{rangeLabel(metric.key, range.max)}</span>
                </div>
              </dd>
            )}
          </div>
        )
      })}
    </dl>
  )
}
