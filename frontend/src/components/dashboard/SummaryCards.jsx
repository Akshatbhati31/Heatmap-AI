import { Flame, Leaf, MapPinned, Thermometer, Waves } from 'lucide-react'
import { motion, useReducedMotion } from 'framer-motion'
import AnimatedValue from '../common/AnimatedValue'
import GlassCard from '../ui/GlassCard'
import MetricCard from '../ui/MetricCard'
import PriorityBadge from '../ui/PriorityBadge'
import { fadeUp, staggerContainer } from '../../animations/variants'
import { getPriorityMeta } from '../../utils/priority'

function OverallPriorityCard({ summary }) {
  const meta = getPriorityMeta(summary.overall_priority_level)

  return (
    <GlassCard className="group p-5">
      <div className="flex items-start justify-between gap-3">
        <span className="data-label leading-relaxed">Overall heat priority</span>
        <span className="grid h-8 w-8 place-items-center rounded-lg border border-white/10 bg-white/[0.03] text-slate-300">
          <Waves size={15} strokeWidth={1.7} />
        </span>
      </div>

      <div className="mt-4 flex items-center gap-4">
        <div
          className="priority-ring h-16 w-16 shrink-0"
          style={{
            '--score': summary.overall_priority_score,
            '--ring-color': meta.ringColor,
          }}
        >
          <div className="text-center">
            <p className="font-display text-lg font-semibold leading-none text-white">
              <AnimatedValue value={summary.overall_priority_score} />
            </p>
            <p className="mt-1 font-mono text-[7px] uppercase tracking-[0.1em] text-slate-600">
              / 100
            </p>
          </div>
        </div>
        <div>
          <PriorityBadge level={summary.overall_priority_level} />
          <p className="mt-2 text-[10px] leading-relaxed text-slate-500">
            Mean of all zone scores
          </p>
        </div>
      </div>

      <div className="absolute inset-x-5 bottom-0 h-px bg-white/[0.04]">
        <div
          className="h-px w-12 bg-gradient-to-r to-transparent transition-all duration-500 group-hover:w-20"
          style={{ backgroundImage: `linear-gradient(90deg, ${meta.ringColor}, transparent)` }}
        />
      </div>
    </GlassCard>
  )
}

export default function SummaryCards({ summary }) {
  const reduceMotion = useReducedMotion()

  const cards = [
    {
      label: 'Zones analysed',
      value: summary.zones_analyzed,
      hint: 'Synthetic demo neighbourhood grid',
      icon: MapPinned,
      accent: 'frost',
    },
    {
      label: 'Critical hotspots',
      value: summary.critical_hotspots,
      hint: 'Priority score at or above 75',
      icon: Flame,
      accent: 'rose',
    },
    {
      label: 'Average surface temp',
      value: summary.average_land_surface_temp_c,
      decimals: 1,
      unit: '°C',
      hint: 'Land-surface temperature — not air temperature',
      icon: Thermometer,
      accent: 'thermal',
    },
    {
      label: 'Average vegetation',
      value: summary.average_vegetation_pct,
      decimals: 1,
      unit: '%',
      hint: 'Illustrative vegetation coverage across zones',
      icon: Leaf,
      accent: 'emerald',
    },
  ]

  return (
    <motion.div
      initial={reduceMotion ? false : 'hidden'}
      animate="visible"
      variants={staggerContainer}
      className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5"
    >
      {cards.map((card) => (
        <motion.div key={card.label} variants={fadeUp}>
          <MetricCard {...card} />
        </motion.div>
      ))}
      <motion.div variants={fadeUp}>
        <OverallPriorityCard summary={summary} />
      </motion.div>
    </motion.div>
  )
}
