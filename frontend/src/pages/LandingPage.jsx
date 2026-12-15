import { useRef, useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  Building2,
  Database,
  Layers,
  Leaf,
  Loader2,
  MapPinned,
  ShieldCheck,
  Sparkles,
  Thermometer,
  Trees,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import HeroCity from '../components/landing/HeroCity'
import Reveal from '../components/common/Reveal'
import Segmented from '../components/ui/Segmented'
import PriorityBadge from '../components/ui/PriorityBadge'
import { useAnalysis } from '../hooks/useAnalysis'
import { useStartAnalysis } from '../hooks/useStartAnalysis'
import useMediaQuery from '../hooks/useMediaQuery'
import useScrollProgress from '../hooks/useScrollProgress'
import {
  INTERVENTION_TYPES,
  METRIC_DEFINITIONS,
  SCORING_WEIGHTS,
} from '../data/methodology'
import { fadeUp, staggerContainer } from '../animations/variants'

const METRIC_ICONS = {
  lst: Thermometer,
  ndvi: Leaf,
  ndbi: Building2,
  vegetation_pct: Trees,
  built_up_pct: Layers,
}

const PREVIEW_ZONES = [
  { id: 'Z-01', name: 'North market', score: 82, level: 'critical', color: '#ff693d' },
  { id: 'Z-02', name: 'Rail yard', score: 71, level: 'high', color: '#ff8e66' },
  { id: 'Z-03', name: 'Canal park', score: 38, level: 'moderate', color: '#f0b45b' },
]

const INTERVENTION_KEYS = Object.keys(INTERVENTION_TYPES)

function SectionHeading({ index, eyebrow, title, lead, action }) {
  return (
    <div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-end">
      <div className="max-w-2xl">
        <div className="flex items-center gap-3">
          <span className="font-mono text-[10px] tracking-[0.2em] text-thermal-500">{index}</span>
          <span className="eyebrow">{eyebrow}</span>
        </div>
        <h2 className="mt-4 text-3xl font-semibold tracking-[-0.02em] text-balance sm:text-4xl">{title}</h2>
      </div>
      <div className="max-w-md">
        {lead && <p className="text-sm leading-relaxed text-slate-400">{lead}</p>}
        {action}
      </div>
    </div>
  )
}

function WorkflowStep({ index, title, line, children }) {
  return (
    <div className="relative flex flex-col border-t border-white/10 pt-5">
      <span className="absolute -top-px left-0 h-px w-10 bg-thermal-500" aria-hidden="true" />
      <div className="flex items-baseline justify-between gap-3">
        <h3 className="font-display text-xl font-semibold text-white">{title}</h3>
        <span className="font-mono text-[10px] tracking-[0.2em] text-slate-600">{index}</span>
      </div>
      <p className="mt-2 text-sm leading-relaxed text-slate-400">{line}</p>
      <div className="mt-5">{children}</div>
    </div>
  )
}

function MetricDetail({ metric }) {
  const Icon = METRIC_ICONS[metric.key] ?? Thermometer
  return (
    <div className="grid gap-5 sm:grid-cols-[auto_1fr]">
      <div className="flex items-center gap-3 sm:flex-col sm:items-start">
        <span className="grid h-11 w-11 place-items-center rounded-xl border border-white/10 bg-white/[0.03] text-frost-300">
          <Icon size={18} strokeWidth={1.6} />
        </span>
        <div>
          <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-slate-500">{metric.symbol}</p>
          <p className="mt-1 font-display text-sm font-medium text-white">{metric.label}</p>
        </div>
      </div>
      <div>
        <p className="text-sm leading-relaxed text-slate-300">{metric.description}</p>
        <p className="mt-3 border-l border-frost-500/30 pl-3 text-[13px] leading-relaxed text-slate-500">
          {metric.interpretation}
        </p>
      </div>
    </div>
  )
}

export default function LandingPage() {
  const reduceMotion = useReducedMotion()
  const { start, pending } = useStartAnalysis()
  const { error } = useAnalysis()
  const canPin = useMediaQuery('(min-width: 1024px)') && !reduceMotion
  const heroRef = useRef(null)
  const progress = useScrollProgress(heroRef, canPin)
  const [metricKey, setMetricKey] = useState('lst')
  const metric = METRIC_DEFINITIONS.find((item) => item.key === metricKey) ?? METRIC_DEFINITIONS[0]

  return (
    <div className="relative">
      {/* Hero */}
      <section ref={heroRef} className={canPin ? 'relative lg:h-[210vh]' : 'relative'}>
        <div className={canPin ? 'sticky top-[88px] flex min-h-[calc(100vh-88px)] items-center' : ''}>
          <div className="mx-auto grid w-full max-w-[1240px] items-center gap-10 px-4 pb-14 pt-4 sm:px-6 lg:grid-cols-[0.94fr_1.06fr] lg:gap-12 lg:px-8 lg:pb-10">
            <motion.div
              initial={reduceMotion ? false : 'hidden'}
              animate="visible"
              variants={staggerContainer}
              className="relative z-10"
            >
              <motion.div
                variants={fadeUp}
                className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.025] px-3 py-1.5 font-mono text-[9px] uppercase tracking-[0.2em] text-slate-400"
              >
                <span className="h-1.5 w-1.5 rounded-full bg-thermal-500 shadow-[0_0_10px_rgba(255,105,61,0.8)]" />
                Thermal Atlas · urban heat intelligence
              </motion.div>

              <motion.h1
                variants={fadeUp}
                className="mt-6 max-w-[16ch] font-display text-[2.5rem] font-semibold leading-[1.02] tracking-[-0.04em] text-balance text-white sm:text-6xl lg:text-[4.15rem]"
              >
                A cooler city starts with a clearer picture.
              </motion.h1>

              <motion.p
                variants={fadeUp}
                className="mt-5 max-w-lg text-[15px] leading-relaxed text-slate-400"
              >
                Understand urban heat. Identify its drivers. Plan interventions where
                they matter, with every score traceable to a measurement.
              </motion.p>

              <motion.div variants={fadeUp} className="mt-7 flex flex-wrap items-center gap-3">
                <button
                  type="button"
                  onClick={start}
                  disabled={pending}
                  className="btn-primary px-6 py-3.5 disabled:cursor-wait disabled:opacity-80"
                >
                  {pending ? <Loader2 size={17} className="animate-spin" /> : <MapPinned size={17} />}
                  {pending ? 'Opening demo analysis' : 'Run demo analysis'}
                  {!pending && <ArrowRight size={16} />}
                </button>
                <Link to="/methodology" className="btn-secondary px-5 py-3.5">
                  Examine the methodology
                </Link>
              </motion.div>

              {error && (
                <motion.div
                  variants={fadeUp}
                  className="mt-5 flex max-w-lg items-start gap-2.5 rounded-xl border border-amber-300/20 bg-amber-400/[0.05] px-3.5 py-3 text-xs leading-relaxed text-amber-100/80"
                >
                  <AlertTriangle size={14} className="mt-0.5 shrink-0 text-amber-300" />
                  <span>{error}</span>
                </motion.div>
              )}

              <motion.div
                variants={fadeUp}
                className="mt-7 flex flex-wrap items-center gap-x-5 gap-y-2 text-[11px] text-slate-500"
              >
                <span className="inline-flex items-center gap-1.5">
                  <ShieldCheck size={13} className="text-frost-400/70" />
                  Transparent rule-based scoring
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Database size={13} className="text-frost-400/70" />
                  Synthetic demo data
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <Sparkles size={13} className="text-frost-400/70" />
                  Gemini optional, fallback always on
                </span>
              </motion.div>

              {canPin && (
                <motion.p
                  variants={fadeUp}
                  className="mt-8 inline-flex items-center gap-3 font-mono text-[9px] uppercase tracking-[0.18em] text-slate-600"
                >
                  <span className="h-8 w-px bg-gradient-to-b from-thermal-500/60 to-transparent" aria-hidden="true" />
                  Scroll to walk the model
                </motion.p>
              )}
            </motion.div>

            <div className="relative min-w-0">
              <HeroCity progress={progress} pinned={canPin} />
            </div>
          </div>
        </div>
      </section>

      {/* Signal strip */}
      <div className="relative z-10 border-y border-white/[0.06] bg-white/[0.012]">
        <div className="mx-auto flex max-w-[1240px] flex-wrap items-center gap-x-7 gap-y-2.5 px-4 py-3.5 font-mono text-[9px] uppercase tracking-[0.18em] text-slate-600 sm:px-6 lg:px-8">
          <span className="text-slate-500">Intelligence stack</span>
          {METRIC_DEFINITIONS.map((item) => (
            <span key={item.key} className="inline-flex items-center gap-2">
              <span className="h-1 w-1 rounded-full bg-frost-500/60" aria-hidden="true" />
              {item.symbol}
            </span>
          ))}
          <span className="inline-flex items-center gap-2">
            <span className="h-1 w-1 rounded-full bg-thermal-500/70" aria-hidden="true" />
            Priority score
          </span>
          <span className="inline-flex items-center gap-2">
            <span className="h-1 w-1 rounded-full bg-frost-500/60" aria-hidden="true" />
            Cooling actions
          </span>
        </div>
      </div>

      {/* Problem */}
      <section className="mx-auto max-w-[1240px] px-4 py-20 sm:px-6 lg:px-8 lg:py-28">
        <Reveal>
          <SectionHeading
            index="01"
            eyebrow="The urban heat problem"
            title="Heat is stored in surfaces. Cooling is a design decision."
            lead="Dense fabric, pavement and sparse canopy hold warmth. Vegetation, shade and reflective materials release it differently. The atlas makes that contrast visible before anyone spends a budget."
          />
        </Reveal>

        <Reveal delay={0.08}>
          <div className="relative mt-10 overflow-hidden rounded-2xl border border-white/10">
            <div className="h-40 w-full bg-[linear-gradient(90deg,#e5462b_0%,#ff693d_34%,#b6a06a_58%,#36c8ae_82%,#1c6b60_100%)] opacity-80 sm:h-48" />
            <div className="absolute inset-0 bg-[linear-gradient(180deg,rgba(8,10,13,0.15),rgba(8,10,13,0.65))]" />
            <div className="absolute inset-0 flex flex-col justify-between p-5 sm:p-7">
              <div className="flex items-center justify-between gap-3 font-mono text-[9px] uppercase tracking-[0.18em] text-white/80">
                <span>Impervious fabric</span>
                <span>Canopy and water</span>
              </div>
              <div className="flex items-end justify-between gap-4">
                <p className="max-w-md font-display text-lg font-medium leading-snug text-white sm:text-2xl">
                  Same city. Two very different surface energy budgets.
                </p>
                <span className="hidden shrink-0 rounded-full border border-white/20 bg-black/20 px-2.5 py-1 font-mono text-[8px] uppercase tracking-[0.16em] text-white/70 sm:inline">
                  Illustrative gradient
                </span>
              </div>
            </div>
          </div>
        </Reveal>

        <div className="mt-8 grid gap-8 sm:grid-cols-3">
          {[
            ['Stored heat', 'Pavement and roofs absorb shortwave radiation and release it slowly, especially after sunset.'],
            ['Sparse shade', 'Limited canopy means less evapotranspiration and fewer cool refuges along walking routes.'],
            ['Design leverage', 'Reflective surfaces, planting and water are local choices. The atlas ranks where each is plausible.'],
          ].map(([title, body], index) => (
            <Reveal key={title} delay={0.08 + index * 0.06}>
              <div className="border-l border-white/10 pl-4">
                <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-slate-600">{`0${index + 1}`}</p>
                <h3 className="mt-2 font-display text-sm font-semibold text-white">{title}</h3>
                <p className="mt-1.5 text-[13px] leading-relaxed text-slate-500">{body}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </section>

      {/* Workflow */}
      <section className="border-y border-white/[0.06] bg-white/[0.012]">
        <div className="mx-auto max-w-[1240px] px-4 py-20 sm:px-6 lg:px-8 lg:py-24">
          <Reveal>
            <SectionHeading
              index="02"
              eyebrow="The workflow"
              title="Detect. Diagnose. Prescribe."
              lead="Three moves, each backed by the same evidence chain. Nothing in the plan exists without a measurement behind it."
            />
          </Reveal>

          <div className="mt-10 grid gap-8 md:grid-cols-3">
            <Reveal delay={0.04}>
              <WorkflowStep index="01" title="Detect" line="Screen every zone for surface heat, vegetation and built-up signals.">
                <ul className="space-y-2">
                  {SCORING_WEIGHTS.map((weight) => (
                    <li key={weight.key} className="flex items-center justify-between gap-3 text-[11px]">
                      <span className="text-slate-500">{weight.label}</span>
                      <span className="font-mono text-slate-300">{weight.weight}%</span>
                    </li>
                  ))}
                </ul>
              </WorkflowStep>
            </Reveal>

            <Reveal delay={0.1}>
              <WorkflowStep index="02" title="Diagnose" line="Turn measurements into threshold findings with the evidence attached.">
                <ul className="space-y-2 text-[12px] text-slate-400">
                  {['Which thresholds were crossed', 'Which factors coincide', 'What the data cannot tell you'].map((item, index) => (
                    <li key={item} className="flex items-center gap-2.5 rounded-lg border border-white/[0.06] px-3 py-2.5">
                      <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${index === 2 ? 'bg-slate-500' : 'bg-thermal-500'}`} aria-hidden="true" />
                      {item}
                    </li>
                  ))}
                </ul>
              </WorkflowStep>
            </Reveal>

            <Reveal delay={0.16}>
              <WorkflowStep index="03" title="Prescribe" line="Rank candidate actions per zone. Costs and cooling impact stay unestimated.">
                <ol className="space-y-2">
                  {['tree_plantation', 'cool_roofs', 'urban_parks'].map((key, index) => (
                    <li key={key} className="flex items-center gap-3 rounded-lg border border-white/[0.06] px-3 py-2.5">
                      <span className="font-mono text-[9px] text-frost-400">{`0${index + 1}`}</span>
                      <span className="text-[12px] text-slate-300">{INTERVENTION_TYPES[key].label}</span>
                    </li>
                  ))}
                </ol>
              </WorkflowStep>
            </Reveal>
          </div>
        </div>
      </section>

      {/* Signals */}
      <section className="mx-auto max-w-[1240px] px-4 py-20 sm:px-6 lg:px-8 lg:py-28">
        <Reveal>
          <SectionHeading
            index="03"
            eyebrow="Environmental signals"
            title="Five measurements, one honest vocabulary."
            lead="Each signal has a definition, a unit and a stated limit. The demo values are illustrative, never presented as live city measurements."
          />
        </Reveal>

        <div className="mt-9 grid gap-6 lg:grid-cols-[0.9fr_1.1fr]">
          <Reveal>
            <div className="panel h-full p-5 sm:p-6">
              <p className="data-label">Select a signal</p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {METRIC_DEFINITIONS.map((item) => (
                  <button
                    key={item.key}
                    type="button"
                    onClick={() => setMetricKey(item.key)}
                    aria-pressed={item.key === metric.key}
                    className={`rounded-lg border px-2.5 py-1.5 font-mono text-[10px] uppercase tracking-[0.12em] transition ${
                      item.key === metric.key
                        ? 'border-frost-500/40 bg-frost-500/10 text-frost-200'
                        : 'border-white/[0.08] text-slate-500 hover:border-white/20 hover:text-slate-300'
                    }`}
                  >
                    {item.symbol}
                  </button>
                ))}
              </div>

              <div className="mt-6 min-h-[190px]">
                <AnimatePresence mode="wait">
                  <motion.div
                    key={metric.key}
                    initial={reduceMotion ? false : { opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={reduceMotion ? { opacity: 0 } : { opacity: 0, y: -6 }}
                    transition={{ duration: 0.22, ease: 'easeOut' }}
                  >
                    <MetricDetail metric={metric} />
                  </motion.div>
                </AnimatePresence>
              </div>

              <p className="mt-6 border-t border-white/[0.06] pt-3 font-mono text-[8px] uppercase tracking-[0.16em] text-slate-600">
                Definitions from the documented methodology · demo values illustrative
              </p>
            </div>
          </Reveal>

          <Reveal delay={0.08}>
            <div className="grid h-full gap-3 sm:grid-cols-2">
              {[
                ['Land-surface temperature', 'Thermal remote sensing of the surface, not the air people breathe.'],
                ['Vegetation indices', 'NDVI and NDBI are spectral proxies, not land-use surveys.'],
                ['Coverage shares', 'Vegetation and built-up percentages describe composition, not condition.'],
                ['Priority score', 'A weighted screening heuristic from 0 to 100, not a probability.'],
              ].map(([title, body], index) => (
                <div
                  key={title}
                  className={`flex flex-col justify-between rounded-xl border border-white/[0.07] bg-white/[0.015] p-4 ${
                    index === 3 ? 'sm:col-span-2' : ''
                  }`}
                >
                  <p className="font-mono text-[8px] uppercase tracking-[0.16em] text-slate-600">{`SIGNAL 0${index + 1}`}</p>
                  <div className="mt-4">
                    <h3 className="font-display text-sm font-semibold text-white">{title}</h3>
                    <p className="mt-1 text-[12px] leading-relaxed text-slate-500">{body}</p>
                  </div>
                </div>
              ))}
            </div>
          </Reveal>
        </div>
      </section>

      {/* Console preview */}
      <section className="border-y border-white/[0.06] bg-white/[0.012]">
        <div className="mx-auto max-w-[1240px] px-4 py-20 sm:px-6 lg:px-8 lg:py-24">
          <Reveal>
            <SectionHeading
              index="04"
              eyebrow="The console"
              title="A geographical workspace, not a wall of charts."
              lead="The real dashboard pairs an interactive Leaflet atlas with a zone inspector, rankings and evidence. This is a schematic preview of that interface, not a live map."
              action={
                <Link
                  to="/dashboard"
                  className="mt-4 inline-flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.16em] text-frost-300 transition hover:text-frost-200"
                >
                  Open the live dashboard
                  <ArrowUpRight size={12} />
                </Link>
              }
            />
          </Reveal>

          <Reveal delay={0.08}>
            <div className="mt-9 overflow-hidden rounded-2xl border border-white/10 bg-ink-900/70">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/[0.07] px-4 py-3">
                <div className="flex items-center gap-2">
                  <span className="h-1.5 w-1.5 rounded-full bg-frost-500" aria-hidden="true" />
                  <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-400">
                    Heat atlas · interface preview
                  </p>
                </div>
                <span className="chip">Illustrative</span>
              </div>

              <div className="grid gap-0 lg:grid-cols-[1.25fr_0.75fr]">
                <div className="relative min-h-[240px] border-b border-white/[0.06] p-4 lg:border-b-0 lg:border-r">
                  <svg viewBox="0 0 420 260" className="h-full w-full" aria-hidden="true">
                    <defs>
                      <pattern id="preview-grid" width="28" height="28" patternUnits="userSpaceOnUse">
                        <path d="M 28 0 L 0 0 0 28" fill="none" stroke="rgba(242,245,247,0.05)" strokeWidth="1" />
                      </pattern>
                    </defs>
                    <rect width="420" height="260" fill="url(#preview-grid)" />
                    <g stroke="#0b0e12" strokeWidth="2">
                      <polygon points="40,60 120,40 160,80 80,104" fill="#ff693d" fillOpacity="0.42" />
                      <polygon points="160,80 240,62 268,100 190,120" fill="#ff8e66" fillOpacity="0.3" />
                      <polygon points="80,104 160,86 190,126 110,146" fill="#f0b45b" fillOpacity="0.28" />
                      <polygon points="240,62 318,46 350,84 270,102" fill="#ff693d" fillOpacity="0.22" />
                      <polygon points="190,120 268,104 296,144 218,162" fill="#36c8ae" fillOpacity="0.24" />
                      <polygon points="110,146 190,128 218,168 138,188" fill="#f0b45b" fillOpacity="0.2" />
                      <polygon points="270,104 348,88 374,128 296,146" fill="#ff693d" fillOpacity="0.26" />
                      <polygon points="218,168 296,150 322,190 244,208" fill="#36c8ae" fillOpacity="0.3" />
                    </g>
                    <g fill="none" stroke="#f2f5f7" strokeWidth="1.4">
                      <polygon points="160,80 240,62 268,100 190,120" strokeDasharray="6 4" />
                    </g>
                    <circle cx="214" cy="92" r="4" fill="#f2f5f7" />
                    <circle cx="214" cy="92" r="9" fill="none" stroke="#f2f5f7" strokeOpacity="0.35" />
                  </svg>
                  <span className="absolute bottom-4 left-4 font-mono text-[8px] uppercase tracking-[0.14em] text-slate-600">
                    Schematic zones · not a live map
                  </span>
                </div>

                <div className="p-4">
                  <p className="data-label">Zone ranking</p>
                  <ul className="mt-3 space-y-2">
                    {PREVIEW_ZONES.map((zone) => (
                      <li key={zone.id} className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[12px] font-medium text-slate-200">{zone.name}</span>
                          <PriorityBadge level={zone.level} />
                        </div>
                        <div className="mt-2 flex items-center gap-2">
                          <div className="h-1 flex-1 overflow-hidden rounded-full bg-white/[0.06]">
                            <div className="h-full rounded-full" style={{ width: `${zone.score}%`, background: zone.color }} />
                          </div>
                          <span className="font-mono text-[10px] text-slate-400">{zone.score}</span>
                        </div>
                      </li>
                    ))}
                  </ul>
                  <p className="mt-3 font-mono text-[8px] uppercase tracking-[0.14em] text-slate-600">
                    Illustrative values
                  </p>
                </div>
              </div>
            </div>
          </Reveal>
        </div>
      </section>

      {/* Interventions */}
      <section className="mx-auto max-w-[1240px] px-4 py-20 sm:px-6 lg:px-8 lg:py-28">
        <Reveal>
          <SectionHeading
            index="05"
            eyebrow="Cooling interventions"
            title="An atlas of actions, not a promise of results."
            lead="Candidate actions come from the zone's own measurements. Implementation complexity is deliberately left unestimated, and no cooling reduction is guaranteed."
          />
        </Reveal>

        <div className="mt-9 grid gap-x-10 sm:grid-cols-2">
          {INTERVENTION_KEYS.map((key, index) => {
            const item = INTERVENTION_TYPES[key]
            return (
              <Reveal key={key} delay={Math.min(index * 0.04, 0.2)}>
                <Link
                  to="/planner"
                  className="group flex items-start gap-4 border-b border-white/[0.07] py-4 transition-colors hover:border-frost-500/30"
                >
                  <span className="mt-0.5 font-mono text-[10px] tracking-[0.16em] text-slate-600 transition-colors group-hover:text-frost-400">
                    {String(index + 1).padStart(2, '0')}
                  </span>
                  <span className="flex-1">
                    <span className="flex items-center justify-between gap-3">
                      <span className="font-display text-sm font-medium text-slate-200 transition-colors group-hover:text-white">
                        {item.label}
                      </span>
                      <ArrowUpRight size={13} className="shrink-0 text-slate-700 transition-colors group-hover:text-frost-400" />
                    </span>
                    <span className="mt-1 block text-[12px] leading-relaxed text-slate-500">{item.summary}</span>
                  </span>
                </Link>
              </Reveal>
            )
          })}
        </div>
      </section>

      {/* Credibility */}
      <section className="border-y border-white/[0.06] bg-white/[0.012]">
        <div className="mx-auto grid max-w-[1240px] gap-10 px-4 py-20 sm:px-6 lg:grid-cols-[1.05fr_0.95fr] lg:items-start lg:px-8 lg:py-24">
          <Reveal>
            <SectionHeading
              index="06"
              eyebrow="Methodology and credibility"
              title="Honest about what this is. Precise about what it does."
            />
            <div className="mt-7 grid gap-6 sm:grid-cols-2">
              <div>
                <p className="data-label text-frost-300">What it is</p>
                <ul className="mt-3 space-y-2 text-[13px] leading-relaxed text-slate-400">
                  {['A rule-based screening heuristic', 'A synthetic demo dataset, clearly labelled', 'A weighted score you can audit', 'A planner with provenance in every export'].map((item) => (
                    <li key={item} className="flex gap-2.5">
                      <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-frost-400" aria-hidden="true" />
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="data-label text-thermal-300">What it is not</p>
                <ul className="mt-3 space-y-2 text-[13px] leading-relaxed text-slate-400">
                  {['A trained ML model', 'Real satellite imagery', 'A causal estimate', 'Decision-grade evidence on its own'].map((item) => (
                    <li key={item} className="flex gap-2.5">
                      <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-thermal-500" aria-hidden="true" />
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
            <Link to="/methodology" className="btn-secondary mt-7 px-4 py-2.5 text-xs">
              Read the full methodology
              <ArrowRight size={14} />
            </Link>
          </Reveal>

          <Reveal delay={0.08}>
            <div className="panel p-5 sm:p-6">
              <div className="flex items-center justify-between gap-3">
                <p className="data-label">Priority score weights</p>
                <span className="chip border-thermal-500/20 text-thermal-200">v1.0.0</span>
              </div>
              <div className="mt-5 space-y-4">
                {SCORING_WEIGHTS.map((weight) => (
                  <div key={weight.key}>
                    <div className="flex items-baseline justify-between gap-3 text-[11px]">
                      <span className="text-slate-400">{weight.label}</span>
                      <span className="font-mono text-slate-300">{weight.weight}%</span>
                    </div>
                    <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-white/[0.06]">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-thermal-500/70 to-thermal-400"
                        style={{ width: `${weight.weight * 2.4}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
              <p className="mt-5 border-t border-white/[0.06] pt-3 text-[11px] leading-relaxed text-slate-500">
                Priority is a weighted screening score from 0 to 100. It is not a
                temperature, a probability or a trained model output.
              </p>
            </div>
          </Reveal>
        </div>
      </section>

      {/* Final CTA */}
      <section className="mx-auto max-w-[1240px] px-4 pb-20 pt-16 sm:px-6 lg:px-8">
        <Reveal>
          <div className="relative overflow-hidden rounded-2xl border border-white/10 bg-ink-900/60 px-6 py-10 sm:px-10 sm:py-12">
            <div className="absolute inset-x-0 top-0 h-px bg-[linear-gradient(90deg,transparent,#ff693d,#36c8ae,transparent)]" />
            <div className="grid gap-8 lg:grid-cols-[1fr_auto] lg:items-center">
              <div>
                <p className="eyebrow">Enter the console</p>
                <h2 className="mt-4 max-w-xl text-3xl font-semibold tracking-[-0.02em] text-balance sm:text-4xl">
                  Screen the demo grid. Inspect the evidence. Build a cooling plan.
                </h2>
                <p className="mt-3 max-w-lg text-sm leading-relaxed text-slate-400">
                  Six synthetic zones, five environmental measurements and one
                  documented pipeline. No satellite credentials required.
                </p>
              </div>
              <div className="flex flex-wrap gap-3">
                <button type="button" onClick={start} disabled={pending} className="btn-primary">
                  {pending ? <Loader2 size={16} className="animate-spin" /> : <MapPinned size={16} />}
                  {pending ? 'Running analysis' : 'Open demo analysis'}
                </button>
                <Link to="/planner" className="btn-secondary">
                  View planner
                </Link>
              </div>
            </div>
          </div>
        </Reveal>
      </section>
    </div>
  )
}
