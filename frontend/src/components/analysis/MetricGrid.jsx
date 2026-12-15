import { Building2, Leaf, Layers, Thermometer } from 'lucide-react'
import { cn } from '../../utils/cn'
import { formatIndex, formatPercent, formatTemp } from '../../utils/format'

const METRIC_CONFIG = [
  {
    key: 'land_surface_temp_c',
    label: 'Land surface temp',
    short: 'LST',
    icon: Thermometer,
    format: (value) => formatTemp(value),
    tone: 'text-thermal-300',
    bar: 'from-thermal-500 to-ember',
    scale: (value) => Math.min(100, Math.max(4, ((value - 25) / 20) * 100)),
  },
  {
    key: 'ndvi',
    label: 'Vegetation index',
    short: 'NDVI',
    icon: Leaf,
    format: (value) => formatIndex(value),
    tone: 'text-emerald-300',
    bar: 'from-emerald-500 to-emerald-300',
    scale: (value) => Math.min(100, Math.max(4, ((value + 0.1) / 0.8) * 100)),
  },
  {
    key: 'ndbi',
    label: 'Built-up index',
    short: 'NDBI',
    icon: Building2,
    format: (value) => formatIndex(value),
    tone: 'text-frost-300',
    bar: 'from-frost-500 to-frost-300',
    scale: (value) => Math.min(100, Math.max(4, ((value + 0.2) / 0.9) * 100)),
  },
  {
    key: 'vegetation_pct',
    label: 'Vegetation cover',
    short: 'VEG',
    icon: Leaf,
    format: (value) => formatPercent(value),
    tone: 'text-emerald-200',
    bar: 'from-emerald-500/80 to-emerald-300/80',
    scale: (value) => Math.min(100, Math.max(4, value)),
  },
  {
    key: 'built_up_pct',
    label: 'Built-up cover',
    short: 'BUILT',
    icon: Layers,
    format: (value) => formatPercent(value),
    tone: 'text-amber-200',
    bar: 'from-amber-500/80 to-amber-300/80',
    scale: (value) => Math.min(100, Math.max(4, value)),
  },
]

export default function MetricGrid({ metrics, compact = false, className }) {
  return (
    <div
      className={cn(
        'grid gap-2.5',
        compact ? 'grid-cols-2 sm:grid-cols-3' : 'grid-cols-2 sm:grid-cols-3 xl:grid-cols-5',
        className,
      )}
    >
      {METRIC_CONFIG.map((metric) => {
        const Icon = metric.icon
        const value = metrics[metric.key]
        return (
          <div key={metric.key} className="glass-inset p-3.5">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-[8px] uppercase tracking-[0.16em] text-slate-600">
                {metric.short}
              </span>
              <Icon size={12} className={metric.tone} />
            </div>
            <p className={cn('mt-2 font-display text-lg font-semibold', metric.tone)}>
              {metric.format(value)}
            </p>
            <p className="mt-0.5 text-[10px] text-slate-500">{metric.label}</p>
            <div className="mt-2.5 h-0.5 overflow-hidden rounded-full bg-white/[0.05]">
              <div
                className={cn('h-full rounded-full bg-gradient-to-r', metric.bar)}
                style={{ width: `${metric.scale(value)}%` }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}
