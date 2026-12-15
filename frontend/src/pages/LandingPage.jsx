import { motion, useReducedMotion } from 'framer-motion'
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  BrainCircuit,
  CheckCircle2,
  Database,
  Leaf,
  Loader2,
  MapPinned,
  Satellite,
  ShieldCheck,
  Sparkles,
  Sprout,
  Thermometer,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import HeroCity from '../components/landing/HeroCity'
import Reveal from '../components/common/Reveal'
import GlassCard from '../components/ui/GlassCard'
import { useAnalysis } from '../hooks/useAnalysis'
import { useStartAnalysis } from '../hooks/useStartAnalysis'
import { PIPELINE_STEPS } from '../data/methodology'
import { fadeUp, staggerContainer } from '../animations/variants'

const FEATURES = [
  {
    number: '01',
    icon: Satellite,
    title: 'Detect',
    subtitle: 'See the thermal pattern',
    description:
      'Map land-surface temperature, vegetation and built-up signals across every demo zone — with provenance attached to each measurement.',
    chips: ['LST', 'NDVI', 'NDBI'],
    tone: 'text-thermal-300 border-thermal-400/20 bg-thermal-500/[0.07]',
  },
  {
    number: '02',
    icon: BrainCircuit,
    title: 'Diagnose',
    subtitle: 'Understand the drivers',
    description:
      'Turn measurements into transparent evidence: which thresholds were crossed, which factors coincide, and what remains uncertain.',
    chips: ['Rule-based score', 'Drivers', 'Evidence'],
    tone: 'text-frost-300 border-frost-300/20 bg-frost-400/[0.07]',
  },
  {
    number: '03',
    icon: Sprout,
    title: 'Prescribe',
    subtitle: 'Rank the cooling actions',
    description:
      'Prioritise tree planting, cool roofs, green roofs, parks and shaded corridors from the zone’s own measurements — never invented data.',
    chips: ['Ranked actions', 'Gemini optional', 'Fallback'],
    tone: 'text-emerald-300 border-emerald-300/20 bg-emerald-400/[0.07]',
  },
]

const QUESTIONS = [
  'Which zones carry the highest land-surface heat signal?',
  'Which environmental factors coincide in those zones?',
  'How much vegetation and built-up surface is present?',
  'Which zones should authorities investigate first?',
  'Which cooling actions are plausible for each zone?',
  'What evidence supports each recommendation?',
]

const SIGNALS = [
  { label: 'LST', value: '42.3°C', width: '86%', className: 'bg-gradient-to-r from-thermal-500 to-ember' },
  { label: 'NDVI', value: '0.08', width: '12%', className: 'bg-gradient-to-r from-emerald-500/60 to-emerald-300' },
  { label: 'Vegetation', value: '8%', width: '8%', className: 'bg-gradient-to-r from-emerald-500/60 to-emerald-300' },
  { label: 'Built-up', value: '86%', width: '86%', className: 'bg-gradient-to-r from-frost-500/70 to-frost-300' },
]

export default function LandingPage() {
  const reduceMotion = useReducedMotion()
  const { start, pending } = useStartAnalysis()
  const { error } = useAnalysis()

  return (
    <div className="relative">
      <section className="relative overflow-hidden">
        <div className="mx-auto grid max-w-[1500px] items-center gap-14 px-4 pb-20 pt-12 sm:px-6 lg:grid-cols-[1.02fr_.98fr] lg:gap-10 lg:px-8 lg:pb-28 lg:pt-20">
          <motion.div
            initial={reduceMotion ? false : 'hidden'}
            animate="visible"
            variants={staggerContainer}
            className="relative z-10"
          >
            <motion.div variants={fadeUp} className="inline-flex items-center gap-2 rounded-full border border-frost-300/15 bg-frost-400/[0.05] px-3 py-1.5 font-mono text-[9px] uppercase tracking-[0.2em] text-frost-300/80 backdrop-blur">
              <span className="h-1.5 w-1.5 rounded-full bg-thermal-500 shadow-[0_0_10px_rgba(255,107,53,.8)]" />
              Urban heat intelligence · demo build
            </motion.div>

            <motion.h1
              variants={fadeUp}
              className="mt-7 max-w-3xl font-display text-[2.65rem] font-semibold leading-[0.98] tracking-[-0.045em] text-balance sm:text-6xl lg:text-[4.4rem]"
            >
              Understand the heat.
              <br />
              <span className="text-gradient-heat">Engineer the cool.</span>
            </motion.h1>

            <motion.p
              variants={fadeUp}
              className="mt-6 max-w-xl text-[15px] leading-relaxed text-slate-400 sm:text-base"
            >
              HEATMAP AI turns urban environmental signals into transparent heat
              priorities and location-specific cooling actions. Built as three
              independent services — geospatial, intelligence and interface.
            </motion.p>

            <motion.div variants={fadeUp} className="mt-8 flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={start}
                disabled={pending}
                className="btn-primary px-6 py-3.5 disabled:cursor-wait disabled:opacity-80"
              >
                {pending ? (
                  <Loader2 size={17} className="animate-spin" />
                ) : (
                  <MapPinned size={17} />
                )}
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
                className="mt-5 flex max-w-xl items-start gap-2.5 rounded-xl border border-amber-300/20 bg-amber-400/[0.06] px-3.5 py-3 text-xs leading-relaxed text-amber-100/80"
              >
                <AlertTriangle size={14} className="mt-0.5 shrink-0 text-amber-300" />
                <span>{error}</span>
              </motion.div>
            )}

            <motion.div
              variants={fadeUp}
              className="mt-8 flex flex-wrap items-center gap-x-5 gap-y-2 text-[11px] text-slate-500"
            >
              <span className="inline-flex items-center gap-1.5">
                <ShieldCheck size={13} className="text-frost-300/70" />
                Transparent rule-based scoring
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Database size={13} className="text-frost-300/70" />
                Synthetic demo data
              </span>
              <span className="inline-flex items-center gap-1.5">
                <Sparkles size={13} className="text-frost-300/70" />
                Gemini optional, fallback always on
              </span>
            </motion.div>

            <motion.div
              variants={fadeUp}
              className="mt-10 flex flex-wrap gap-7 border-t border-white/[0.06] pt-5"
            >
              {[
                ['06', 'demo zones'],
                ['05', 'environmental metrics'],
                ['03', 'independent services'],
              ].map(([value, label]) => (
                <div key={label}>
                  <p className="font-display text-lg font-semibold text-slate-100">{value}</p>
                  <p className="mt-0.5 font-mono text-[9px] uppercase tracking-[0.14em] text-slate-600">
                    {label}
                  </p>
                </div>
              ))}
            </motion.div>
          </motion.div>

          <div className="relative">
            <HeroCity />
          </div>
        </div>
      </section>

      <div className="relative z-10 border-y border-white/[0.06] bg-white/[0.015]">
        <div className="mx-auto flex max-w-[1500px] flex-wrap items-center gap-x-8 gap-y-3 px-4 py-3.5 font-mono text-[9px] uppercase tracking-[0.18em] text-slate-600 sm:px-6 lg:px-8">
          <span className="text-slate-500">Intelligence stack</span>
          {['Land-surface temperature', 'NDVI', 'NDBI', 'Vegetation cover', 'Built-up cover', 'Priority score', 'Cooling actions'].map(
            (item) => (
              <span key={item} className="inline-flex items-center gap-2">
                <span className="h-1 w-1 rounded-full bg-frost-400/40" />
                {item}
              </span>
            ),
          )}
        </div>
      </div>

      <section className="mx-auto max-w-[1500px] px-4 py-20 sm:px-6 lg:px-8 lg:py-28">
        <Reveal>
          <div className="eyebrow">The platform</div>
          <div className="mt-4 flex flex-col justify-between gap-5 lg:flex-row lg:items-end">
            <h2 className="max-w-2xl text-3xl font-semibold sm:text-4xl">
              From thermal signal to a defensible cooling plan.
            </h2>
            <p className="max-w-md text-sm leading-relaxed text-slate-500">
              A scientific command centre for screening urban heat. Every score is
              explainable, every recommendation traces back to a measurement.
            </p>
          </div>
        </Reveal>

        <div className="mt-10 grid gap-4 lg:grid-cols-3">
          {FEATURES.map((feature, index) => {
            const Icon = feature.icon
            return (
              <Reveal key={feature.title} delay={index * 0.08}>
                <GlassCard interactive className="group h-full p-6 sm:p-7">
                  <div className="flex items-start justify-between">
                    <span
                      className={`grid h-11 w-11 place-items-center rounded-xl border ${feature.tone}`}
                    >
                      <Icon size={19} strokeWidth={1.6} />
                    </span>
                    <span className="font-mono text-[10px] tracking-[0.2em] text-slate-700">
                      {feature.number}
                    </span>
                  </div>
                  <p className="mt-7 font-mono text-[9px] uppercase tracking-[0.2em] text-slate-500">
                    {feature.subtitle}
                  </p>
                  <h3 className="mt-1 text-2xl font-semibold">{feature.title}</h3>
                  <p className="mt-3 text-sm leading-relaxed text-slate-400">
                    {feature.description}
                  </p>
                  <div className="mt-6 flex flex-wrap gap-1.5">
                    {feature.chips.map((chip) => (
                      <span key={chip} className="chip">
                        {chip}
                      </span>
                    ))}
                  </div>
                  <div className="mt-7 flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.16em] text-slate-600 transition group-hover:text-frost-300">
                    Inspect in console
                    <ArrowUpRight size={11} />
                  </div>
                </GlassCard>
              </Reveal>
            )
          })}
        </div>
      </section>

      <section className="relative border-y border-white/[0.06] bg-ink-900/30">
        <div className="mx-auto grid max-w-[1500px] gap-10 px-4 py-20 sm:px-6 lg:grid-cols-[1.05fr_.95fr] lg:px-8 lg:py-24">
          <Reveal>
            <div className="eyebrow">Decision questions</div>
            <h2 className="mt-4 max-w-xl text-3xl font-semibold sm:text-4xl">
              Designed around the questions heat planners actually ask.
            </h2>
            <p className="mt-4 max-w-lg text-sm leading-relaxed text-slate-500">
              Not a wall of charts. A structured line of reasoning from surface
              measurements to candidate actions — with the limits stated openly.
            </p>

            <div className="mt-8 grid gap-2.5">
              {QUESTIONS.map((question) => (
                <div
                  key={question}
                  className="flex items-start gap-3 rounded-xl border border-white/[0.05] bg-white/[0.02] px-3.5 py-3"
                >
                  <CheckCircle2 size={15} className="mt-0.5 shrink-0 text-emerald-300/70" />
                  <span className="text-sm leading-relaxed text-slate-400">{question}</span>
                </div>
              ))}
            </div>
          </Reveal>

          <Reveal delay={0.12}>
            <GlassCard className="relative h-full min-h-[470px] p-6 sm:p-8">
              <div className="scan-overlay" />
              <div className="relative">
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <p className="data-label">Interface preview</p>
                    <h3 className="mt-1 text-lg font-semibold">Zone signal profile</h3>
                  </div>
                  <span className="chip">Illustrative</span>
                </div>

                <div className="mt-7 flex items-center gap-5">
                  <div
                    className="priority-ring h-24 w-24 shrink-0"
                    style={{ '--score': 88, '--ring-color': '#ff6b35' }}
                  >
                    <div className="text-center">
                      <p className="font-display text-2xl font-semibold text-white">88</p>
                      <p className="font-mono text-[7px] uppercase tracking-[0.12em] text-thermal-300">
                        critical
                      </p>
                    </div>
                  </div>
                  <div>
                    <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-600">
                      Sample Zone 01
                    </p>
                    <p className="mt-1 text-sm leading-relaxed text-slate-400">
                      High surface heat coincides with sparse vegetation and dense
                      built-up cover.
                    </p>
                  </div>
                </div>

                <div className="mt-7 space-y-4">
                  {SIGNALS.map((signal) => (
                    <div key={signal.label}>
                      <div className="flex items-center justify-between text-[11px]">
                        <span className="text-slate-500">{signal.label}</span>
                        <span className="font-mono text-slate-300">{signal.value}</span>
                      </div>
                      <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-white/[0.05]">
                        <div
                          className={`h-full rounded-full ${signal.className}`}
                          style={{ width: signal.width }}
                        />
                      </div>
                    </div>
                  ))}
                </div>

                <div className="mt-7 rounded-xl border border-emerald-300/15 bg-emerald-400/[0.04] p-4">
                  <div className="flex items-center gap-2">
                    <Leaf size={14} className="text-emerald-300" />
                    <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-emerald-200/80">
                      Top candidate action
                    </p>
                  </div>
                  <p className="mt-2 text-sm text-slate-300">Increase tree cover and shaded canopy</p>
                  <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
                    Requires planting space, water and a site survey. No cooling
                    reduction is guaranteed.
                  </p>
                </div>

                <p className="mt-5 font-mono text-[8px] uppercase tracking-[0.16em] text-slate-700">
                  Illustrative demo values · not satellite observations
                </p>
              </div>
            </GlassCard>
          </Reveal>
        </div>
      </section>

      <section className="mx-auto max-w-[1500px] px-4 py-20 sm:px-6 lg:px-8 lg:py-24">
        <Reveal>
          <div className="eyebrow">Integration architecture</div>
          <div className="mt-4 flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
            <h2 className="max-w-2xl text-3xl font-semibold sm:text-4xl">
              Three services. One accountable pipeline.
            </h2>
            <p className="max-w-md text-sm leading-relaxed text-slate-500">
              Clean seams, documented contracts, no circular dependencies. Each
              developer can work independently.
            </p>
          </div>
        </Reveal>

        <div className="mt-10 grid gap-4 lg:grid-cols-3">
          {PIPELINE_STEPS.map((step, index) => (
            <Reveal key={step.title} delay={index * 0.08}>
              <GlassCard className="relative h-full p-6">
                <div className="flex items-start justify-between gap-4">
                  <span className="font-display text-4xl font-semibold text-white/[0.08]">
                    {step.number}
                  </span>
                  <span className="chip">Port {step.port}</span>
                </div>
                <h3 className="mt-5 text-lg font-semibold">{step.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-400">
                  {step.description}
                </p>
                {index < PIPELINE_STEPS.length - 1 && (
                  <span className="absolute -right-2.5 top-1/2 hidden h-5 w-5 -translate-y-1/2 items-center justify-center rounded-full border border-white/10 bg-ink-900 text-slate-600 lg:flex">
                    <ArrowRight size={11} />
                  </span>
                )}
              </GlassCard>
            </Reveal>
          ))}
        </div>

        <Reveal delay={0.15}>
          <div className="mt-4 flex flex-col items-start justify-between gap-3 rounded-xl border border-white/[0.06] bg-white/[0.02] px-4 py-3 sm:flex-row sm:items-center">
            <p className="font-mono text-[10px] leading-relaxed tracking-[0.04em] text-slate-500">
              Browser → ML &amp; AI :8000 → Geospatial :8001 · documented HTTP only
            </p>
            <Link
              to="/methodology"
              className="inline-flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.16em] text-frost-300/80 transition hover:text-frost-300"
            >
              Read the contract
              <ArrowRight size={11} />
            </Link>
          </div>
        </Reveal>
      </section>

      <section className="mx-auto max-w-[1500px] px-4 pb-24 sm:px-6 lg:px-8">
        <Reveal>
          <div className="relative overflow-hidden rounded-3xl border border-white/[0.08] bg-ink-900/50 p-8 sm:p-12">
            <div className="absolute -right-20 -top-28 h-80 w-80 rounded-full bg-thermal-500/[0.12] blur-3xl" />
            <div className="absolute -bottom-32 -left-24 h-80 w-80 rounded-full bg-frost-500/[0.1] blur-3xl" />
            <div className="relative grid gap-8 lg:grid-cols-[1fr_auto] lg:items-center">
              <div>
                <div className="eyebrow">Enter the console</div>
                <h2 className="mt-4 max-w-2xl text-3xl font-semibold sm:text-4xl">
                  Screen the demo grid. Inspect the evidence. Build a cooling plan.
                </h2>
                <p className="mt-3 max-w-xl text-sm leading-relaxed text-slate-500">
                  Six synthetic zones, five environmental measurements, one clearly
                  labelled pipeline. No satellite credentials required.
                </p>
              </div>
              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  onClick={start}
                  disabled={pending}
                  className="btn-primary"
                >
                  {pending ? <Loader2 size={16} className="animate-spin" /> : <Thermometer size={16} />}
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
