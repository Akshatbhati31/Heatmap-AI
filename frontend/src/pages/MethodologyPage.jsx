import {
  AlertTriangle,
  ArrowRight,
  BookOpen,
  BrainCircuit,
  Building2,
  CheckCircle2,
  Cloud,
  Database,
  ExternalLink,
  Layers,
  Leaf,
  Satellite,
  ShieldCheck,
  Sparkles,
  Thermometer,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import Reveal from '../components/common/Reveal'
import GlassCard from '../components/ui/GlassCard'
import {
  INTERVENTION_TYPES,
  LIMITATIONS,
  METRIC_DEFINITIONS,
  PIPELINE_STEPS,
  PRIORITY_LEVELS,
  SCORING_WEIGHTS,
} from '../data/methodology'
import { cn } from '../utils/cn'
import { getPriorityMeta } from '../utils/priority'

const METRIC_ICONS = {
  lst: Thermometer,
  ndvi: Leaf,
  ndbi: Building2,
  vegetation_pct: Layers,
  built_up_pct: Building2,
}

const INTERVENTION_TRIGGERS = [
  { id: 'tree_plantation', trigger: 'NDVI < 0.30 or vegetation cover < 35%' },
  { id: 'urban_parks', trigger: 'Vegetation < 35% and built-up < 85%' },
  { id: 'green_roofs', trigger: 'Built-up ≥ 45% and NDBI ≥ 0.10' },
  { id: 'cool_roofs', trigger: 'Built-up ≥ 45% and LST ≥ 35°C' },
  { id: 'reflective_roads', trigger: 'Built-up ≥ 50% and LST ≥ 36°C' },
  { id: 'shaded_corridors', trigger: 'Built-up ≥ 55% and LST ≥ 36°C' },
  { id: 'permeable_surfaces', trigger: 'Built-up ≥ 50%' },
  { id: 'preserve_canopy', trigger: 'Vegetation cover ≥ 40%' },
]

export default function MethodologyPage() {
  return (
    <div className="page-shell">
      <div className="grid gap-8 lg:grid-cols-[1.25fr_.75fr] lg:items-end">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="eyebrow">Methodology</span>
            <span className="chip">Transparent by design</span>
          </div>
          <h1 className="mt-4 max-w-3xl text-4xl font-semibold leading-tight sm:text-5xl">
            What the numbers mean. <span className="text-gradient-cool">What they do not.</span>
          </h1>
          <p className="mt-5 max-w-2xl text-sm leading-relaxed text-slate-400">
            HEATMAP AI is a screening and explanation layer, not a sensor, a causal
            model or an implementation plan. This page documents every metric, weight
            and fallback in the prototype.
          </p>
        </div>

        <GlassCard className="p-5">
          <div className="flex items-center gap-2">
            <BookOpen size={14} className="text-frost-300" />
            <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-400">
              Implementation contract
            </p>
          </div>
          <div className="mt-4 space-y-2.5 font-mono text-[10px] leading-relaxed text-slate-500">
            <p>
              <span className="text-slate-300">Frontend</span> → ML &amp; AI :8000
            </p>
            <p>
              <span className="text-slate-300">ML &amp; AI</span> → Geospatial :8001
            </p>
            <p>
              <span className="text-slate-300">Contract</span> · API_CONTRACT.md
            </p>
          </div>
          <div className="mt-4 flex flex-wrap gap-2">
            <a
              href="http://localhost:8000/docs"
              target="_blank"
              rel="noreferrer"
              className="btn-secondary px-3 py-2 text-[11px]"
            >
              ML API docs
              <ExternalLink size={11} />
            </a>
            <a
              href="http://localhost:8001/docs"
              target="_blank"
              rel="noreferrer"
              className="btn-ghost border border-white/10 px-3 py-2 text-[11px]"
            >
              Geo API docs
              <ExternalLink size={11} />
            </a>
          </div>
        </GlassCard>
      </div>

      <div className="mt-10">
        <Reveal>
          <div className="grid gap-3 lg:grid-cols-3">
            {PIPELINE_STEPS.map((step, index) => {
              const Icon = [Satellite, BrainCircuit, Sparkles][index]
              return (
                <GlassCard key={step.title} className="relative p-5">
                  <div className="flex items-center justify-between">
                    <span className="grid h-9 w-9 place-items-center rounded-lg border border-white/[0.08] bg-white/[0.03] text-frost-300">
                      <Icon size={15} />
                    </span>
                    <span className="chip">:{step.port}</span>
                  </div>
                  <h2 className="mt-4 text-base font-semibold">{step.title}</h2>
                  <p className="mt-1.5 text-[11px] leading-relaxed text-slate-500">
                    {step.description}
                  </p>
                  {index < PIPELINE_STEPS.length - 1 && (
                    <span className="absolute -right-2.5 top-1/2 hidden h-5 w-5 -translate-y-1/2 place-items-center rounded-full border border-white/10 bg-ink-900 text-slate-600 lg:grid">
                      <ArrowRight size={10} />
                    </span>
                  )}
                </GlassCard>
              )
            })}
          </div>
        </Reveal>
      </div>

      <section id="scoring" className="mt-16">
        <Reveal>
          <div className="eyebrow">Risk scoring</div>
          <div className="mt-3 flex flex-col justify-between gap-4 lg:flex-row lg:items-end">
            <div>
              <h2 className="text-3xl font-semibold">A weighted, rule-based baseline</h2>
              <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-500">
                No Random Forest has been trained because no labelled training dataset
                exists in this milestone. Every score can be reproduced from the five
                measurements and the published weights.
              </p>
            </div>
            <span className="chip w-fit border-amber-300/20 bg-amber-400/[0.05] text-amber-200">
              Not a trained ML model
            </span>
          </div>
        </Reveal>

        <div className="mt-7 grid gap-4 lg:grid-cols-[1.25fr_.75fr]">
          <Reveal>
            <GlassCard className="p-5 sm:p-6">
              <div className="flex items-center justify-between gap-3">
                <p className="data-label">Metric weights</p>
                <span className="font-mono text-[9px] text-slate-600">Total 100%</span>
              </div>
              <div className="mt-5 space-y-4">
                {SCORING_WEIGHTS.map((weight) => (
                  <div key={weight.key}>
                    <div className="flex items-center justify-between gap-3">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[10px] text-slate-300">{weight.label}</span>
                        <span className="hidden text-[9px] text-slate-600 sm:inline">
                          {weight.normalization}
                        </span>
                      </div>
                      <span className="font-mono text-[10px] text-frost-300">{weight.weight}%</span>
                    </div>
                    <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-white/[0.05]">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-frost-500/70 to-thermal-500/80"
                        style={{ width: `${weight.weight * 2.4}%` }}
                      />
                    </div>
                  </div>
                ))}
              </div>
              <p className="mt-5 border-t border-white/[0.06] pt-4 font-mono text-[9px] leading-relaxed text-slate-600">
                score = Σ(normalised metric × weight) × 100 · clipped to 0–100
              </p>
            </GlassCard>
          </Reveal>

          <Reveal delay={0.08}>
            <GlassCard className="p-5 sm:p-6">
              <p className="data-label">Priority bands</p>
              <div className="mt-4 space-y-2">
                {PRIORITY_LEVELS.map((level) => {
                  const meta = getPriorityMeta(level.level)
                  return (
                    <div
                      key={level.level}
                      className="flex items-center justify-between rounded-lg border border-white/[0.06] bg-white/[0.018] px-3 py-2.5"
                    >
                      <div className="flex items-center gap-2">
                        <span className={cn('h-1.5 w-1.5 rounded-full', meta.dot)} />
                        <span className={cn('text-[11px] font-medium capitalize', meta.text)}>
                          {level.level}
                        </span>
                      </div>
                      <span className="font-mono text-[9px] text-slate-500">
                        {level.min === 0 ? '< 40' : `≥ ${level.min}`}
                      </span>
                    </div>
                  )
                })}
              </div>
              <p className="mt-5 text-[10px] leading-relaxed text-slate-600">
                Overall priority is the mean zone score. It is a relative screening
                signal, not a measure of human heat exposure.
              </p>
            </GlassCard>
          </Reveal>
        </div>
      </section>

      <section className="mt-16">
        <Reveal>
          <div className="eyebrow">Metric definitions</div>
          <h2 className="mt-3 text-3xl font-semibold">Five environmental signals</h2>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-500">
            Each measurement answers a different question. None of them is air
            temperature by itself.
          </p>
        </Reveal>

        <div className="mt-6 grid gap-3 md:grid-cols-2 xl:grid-cols-3">
          {METRIC_DEFINITIONS.map((metric, index) => {
            const Icon = METRIC_ICONS[metric.key] ?? Thermometer
            return (
              <Reveal key={metric.key} delay={index * 0.04}>
                <GlassCard className="h-full p-5">
                  <div className="flex items-start justify-between gap-3">
                    <span className="grid h-9 w-9 place-items-center rounded-lg border border-white/[0.08] bg-white/[0.03] text-frost-300">
                      <Icon size={15} />
                    </span>
                    <span className="font-mono text-[10px] tracking-[0.16em] text-slate-600">
                      {metric.symbol}
                    </span>
                  </div>
                  <h3 className="mt-4 text-sm font-semibold">{metric.label}</h3>
                  <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
                    {metric.description}
                  </p>
                  <p className="mt-3 border-t border-white/[0.05] pt-3 text-[10px] leading-relaxed text-slate-600">
                    {metric.interpretation}
                  </p>
                </GlassCard>
              </Reveal>
            )
          })}
        </div>
      </section>

      <section className="mt-16">
        <Reveal>
          <div className="eyebrow">Intervention logic</div>
          <div className="mt-3 flex flex-col justify-between gap-3 lg:flex-row lg:items-end">
            <div>
              <h2 className="text-3xl font-semibold">Actions follow measurements</h2>
              <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-500">
                Candidate actions are filtered by transparent trigger thresholds and
                ranked by a suitability score derived from the same measurements.
              </p>
            </div>
            <span className="chip w-fit">8 action types</span>
          </div>
        </Reveal>

        <div className="mt-6 grid gap-2.5 md:grid-cols-2">
          {INTERVENTION_TRIGGERS.map((item, index) => (
            <Reveal key={item.id} delay={index * 0.03}>
              <div className="flex items-start gap-3 rounded-xl border border-white/[0.06] bg-white/[0.018] px-4 py-3">
                <span className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-md border border-emerald-300/15 bg-emerald-400/[0.05] font-mono text-[8px] text-emerald-300">
                  {String(index + 1).padStart(2, '0')}
                </span>
                <div>
                  <p className="text-[12px] font-medium text-slate-300">
                    {INTERVENTION_TYPES[item.id]?.label ?? item.id}
                  </p>
                  <p className="mt-0.5 font-mono text-[9px] text-slate-600">{item.trigger}</p>
                </div>
              </div>
            </Reveal>
          ))}
        </div>

        <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-amber-300/15 bg-amber-400/[0.04] px-4 py-3">
          <AlertTriangle size={14} className="mt-0.5 shrink-0 text-amber-300" />
          <p className="text-[11px] leading-relaxed text-slate-500">
            Implementation complexity, costs, land availability and guaranteed
            temperature reductions are not estimated. The API returns{' '}
            <code className="text-slate-400">implementation_complexity: null</code> with
            a site-survey note instead of inventing values.
          </p>
        </div>
      </section>

      <section className="mt-16 grid gap-4 lg:grid-cols-2">
        <Reveal>
          <GlassCard className="h-full p-6">
            <div className="flex items-center gap-2">
              <Cloud size={15} className="text-frost-300" />
              <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-400">
                Optional Gemini layer
              </p>
            </div>
            <h2 className="mt-3 text-xl font-semibold">Explanation, not authority</h2>
            <p className="mt-2 text-[12px] leading-relaxed text-slate-500">
              Gemini receives the computed analysis and is asked to explain the
              measurements and candidate actions. It is instructed not to invent
              observations, costs, cooling percentages or land availability. Scores
              and ranked actions stay deterministic.
            </p>
            <div className="mt-4 grid gap-2">
              {[
                'Server-side API key only — never exposed to the browser',
                'Invalid JSON or timeout → deterministic fallback',
                'Missing key/model → deterministic fallback',
                'Synthetic data remains labelled as synthetic',
              ].map((item) => (
                <div key={item} className="flex items-start gap-2">
                  <CheckCircle2 size={12} className="mt-0.5 shrink-0 text-emerald-300/70" />
                  <span className="text-[11px] text-slate-500">{item}</span>
                </div>
              ))}
            </div>
          </GlassCard>
        </Reveal>

        <Reveal delay={0.08}>
          <GlassCard className="h-full p-6">
            <div className="flex items-center gap-2">
              <Database size={15} className="text-amber-300" />
              <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-400">
                Data provenance
              </p>
            </div>
            <h2 className="mt-3 text-xl font-semibold">Synthetic demo, clearly stated</h2>
            <p className="mt-2 text-[12px] leading-relaxed text-slate-500">
              The default geospatial provider generates six illustrative polygons and
              thresholds in a configurable test area. No Google Earth Engine
              credentials are required. No live satellite result is fabricated.
            </p>
            <div className="mt-4 rounded-xl border border-white/[0.06] bg-ink-950/40 p-3">
              <p className="font-mono text-[9px] uppercase tracking-[0.12em] text-slate-600">
                Current provider
              </p>
              <p className="mt-1 text-[11px] text-slate-300">
                Synthetic demo dataset · not satellite-observed
              </p>
              <p className="mt-1 text-[10px] leading-relaxed text-slate-600">
                A provider interface is ready for real observations with acquisition
                dates and quality flags.
              </p>
            </div>
          </GlassCard>
        </Reveal>
      </section>

      <section className="mt-16">
        <Reveal>
          <div className="flex items-center gap-2">
            <ShieldCheck size={15} className="text-rose-300" />
            <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-400">
              Limitations
            </p>
          </div>
          <h2 className="mt-3 text-3xl font-semibold">What this prototype cannot conclude</h2>
        </Reveal>

        <div className="mt-6 grid gap-2.5 md:grid-cols-2">
          {LIMITATIONS.map((limitation, index) => (
            <Reveal key={limitation} delay={index * 0.03}>
              <div className="flex items-start gap-2.5 rounded-xl border border-white/[0.06] bg-white/[0.018] px-4 py-3">
                <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-rose-400/70" />
                <p className="text-[11px] leading-relaxed text-slate-500">{limitation}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </section>

      <Reveal className="mt-12">
        <div className="flex flex-col items-start justify-between gap-4 rounded-2xl border border-white/[0.07] bg-white/[0.02] p-6 sm:flex-row sm:items-center">
          <div>
            <p className="font-display text-lg font-semibold">Ready to inspect the demo?</p>
            <p className="mt-1 text-xs text-slate-500">
              The console runs against synthetic data and never requires satellite credentials.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link to="/dashboard" className="btn-primary">
              Open command centre
            </Link>
            <Link to="/planner" className="btn-secondary">
              Cooling planner
            </Link>
          </div>
        </div>
      </Reveal>
    </div>
  )
}
