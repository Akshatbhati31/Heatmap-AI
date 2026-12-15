import { useMemo, useRef, useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { AlertTriangle, ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import HeroCity from '../components/landing/HeroCity'
import GlassReveal from '../components/brand/GlassReveal'
import GlassButton from '../components/ui/GlassButton'
import LiquidGlass, { GLASS } from '../components/ui/LiquidGlass'
import { THERMAL_STEPS, nightMix } from '../components/landing/stageMath'
import ProblemSection from '../components/landing/ProblemSection'
import SignalsSection from '../components/landing/SignalsSection'
import WorkspaceSection from '../components/landing/WorkspaceSection'
import InterventionsSection from '../components/landing/InterventionsSection'
import MethodSection from '../components/landing/MethodSection'
import Segmented from '../components/ui/Segmented'
import { useAnalysis } from '../hooks/useAnalysis'
import { useStartAnalysis } from '../hooks/useStartAnalysis'
import useMediaQuery from '../hooks/useMediaQuery'
import useScrollProgress from '../hooks/useScrollProgress'
import useLenis from '../hooks/useLenis'
import { cn } from '../utils/cn'

const STAGES = [
  {
    key: 'massing',
    label: 'Massing',
    title: 'A district, as built',
    body: 'Blocks, streets, a river and parks. Every reading starts from the physical fabric of the city.',
  },
  {
    key: 'surface',
    label: 'Surface heat',
    title: 'Where surfaces run hot',
    body: 'Dense roofs and wide paving absorb sun and re-radiate it. Water and canopy stay cooler. This is a surface reading, not the air temperature people feel.',
  },
  {
    key: 'signals',
    label: 'Signals',
    title: 'Why they run hot',
    body: 'High built-up cover and sparse canopy coincide in the hottest cells. Heatmap AI weighs the same signals: NDBI, NDVI, vegetation and built-up share.',
  },
  {
    key: 'cooling',
    label: 'Cooling',
    title: 'Where to act first',
    body: 'Candidate actions go where heat and its drivers concentrate: cool and green roofs, trees along hot avenues. Placement is illustrative; no cooling effect is modelled.',
  },
]

function StageLegend({ stage, night }) {
  const text = night ? 'text-night-muted' : 'text-ink-3'
  if (stage === 1) {
    return (
      <div className="mt-5">
        <div className="flex h-2.5 w-56 overflow-hidden rounded-sm" aria-hidden="true">
          {THERMAL_STEPS.map((color) => (
            <span key={color} className="flex-1" style={{ background: color }} />
          ))}
        </div>
        <div className={cn('mt-1.5 flex w-56 justify-between text-xs', text)}>
          <span>Cooler</span>
          <span>Hotter, illustrative</span>
        </div>
      </div>
    )
  }
  const items =
    stage === 2
      ? [
          ['#BDB7A8', 'Built-up, paved'],
          ['#57A06A', 'Canopy'],
          ['#1F3A40', 'Water'],
        ]
      : stage === 3
        ? [
            ['#FAFCFB', 'Cool roof'],
            ['#6F9A62', 'Green roof'],
            ['#3E7247', 'Street tree'],
          ]
        : null
  if (!items) return null
  return (
    <ul className="mt-5 flex flex-wrap gap-x-5 gap-y-2">
      {items.map(([color, name]) => (
        <li key={name} className={cn('flex items-center gap-2 text-xs', text)}>
          <span className="h-3 w-3 rounded-[3px] ring-1 ring-black/15" style={{ background: color }} aria-hidden="true" />
          {name}
        </li>
      ))}
    </ul>
  )
}

function HeroCopy({ start, pending, error, tone = 'light' }) {
  return (
    <div>
      <div className="flex items-center gap-6">
        <GlassReveal size={72} className="-my-1" />
        <p className={cn('kicker', tone === 'night' && 'text-night-muted')}>Urban heat screening, demo build</p>
      </div>
      <h1 className="display-xl hero-title mt-5 max-w-[14ch] text-balance">See which blocks run hottest, and why.</h1>
      <p className="lede mt-6 max-w-[42ch]">
        Heatmap AI screens city zones for land-surface heat, sparse vegetation and dense
        built-up cover, explains what drives each score, and ranks the cooling actions worth
        investigating first.
      </p>
      <div className="mt-8 flex flex-wrap items-center gap-3">
        <GlassButton tone="ink" size="lg" icon={ArrowRight} loading={pending} onClick={start}>
          {pending ? 'Running analysis' : 'Run the demo analysis'}
        </GlassButton>
        <GlassButton as={Link} to="/methodology" size="lg">
          How the score works
        </GlassButton>
      </div>
      {error && (
        <p role="alert" className="mt-5 flex max-w-lg items-start gap-2 rounded-[10px] border border-heat-critical/40 bg-paper p-3 text-sm text-heat-ink-critical">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          {error}
        </p>
      )}
      <dl className="mt-10 flex flex-wrap gap-x-8 gap-y-3 text-sm">
        {[
          ['5', 'measurements per zone'],
          ['8', 'cooling action types'],
          ['1', 'published scoring formula'],
        ].map(([n, label]) => (
          <div key={label} className="flex items-baseline gap-2">
            <dt className="num text-lg text-ink">{n}</dt>
            <dd className="text-ink-3">{label}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

/** Desktop: pinned, scroll-driven model with four readings. */
function PinnedStory({ start, pending, error }) {
  const ref = useRef(null)
  const reduceMotion = useReducedMotion()
  const progress = useScrollProgress(ref, true)
  const night = nightMix(progress)
  const stage = Math.min(3, Math.round(progress * 3))
  const heroVisible = progress < 0.07
  const isNight = night > 0.5
  const bg = `color-mix(in srgb, #0E1417 ${Math.round(night * 100)}%, #E8EBE9)`

  const jump = (index) => {
    const el = ref.current
    if (!el) return
    const top = el.getBoundingClientRect().top + window.scrollY
    const span = el.offsetHeight - window.innerHeight
    window.scrollTo({ top: top + (span * index) / 3 + (index ? 2 : 0), behavior: reduceMotion ? 'auto' : 'smooth' })
  }

  return (
    <section ref={ref} className="relative" style={{ height: '440vh' }} aria-label="Illustrative district model">
      <div
        className="sticky top-0 h-screen overflow-hidden"
        style={{ background: bg }}
        data-tone={isNight ? 'night' : undefined}
      >
        <HeroCity progress={progress} className="absolute inset-0" />

        <div className="relative mx-auto flex h-full max-w-[1440px] items-center px-10">
          {heroVisible ? (
            <motion.div
              key="hero"
              initial={reduceMotion ? false : { opacity: 0, y: 24 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.8, ease: [0.16, 1, 0.3, 1] }}
              className="relative z-10 max-w-[540px] pt-10"
            >
              <HeroCopy start={start} pending={pending} error={error} />
            </motion.div>
          ) : (
            <motion.div
              key={STAGES[stage].key}
              initial={{ opacity: 0, x: -16 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.5, ease: [0.16, 1, 0.3, 1] }}
              className={cn('relative z-10 max-w-[380px]', isNight && 'on-night')}
            >
              <p className={cn('num text-sm', isNight ? 'text-night-muted' : 'text-ink-3')}>
                {String(stage + 1).padStart(2, '0')} / 04 · {STAGES[stage].label}
              </p>
              <h2 className={cn('display-lg mt-3', isNight && 'text-night-text')}>{STAGES[stage].title}</h2>
              <p className={cn('mt-4 text-[1.0625rem] leading-relaxed', isNight ? 'text-night-muted' : 'text-ink-2')}>
                {STAGES[stage].body}
              </p>
              <StageLegend stage={stage} night={isNight} />
            </motion.div>
          )}
        </div>

        <div className="absolute inset-x-0 bottom-0 z-10">
          <div className="mx-auto flex max-w-[1440px] flex-col items-end gap-2 px-10 pb-6">
            <p className={cn('px-3 text-xs', isNight ? 'text-night-muted' : 'text-ink-3')}>
              Illustrative procedural model. Not satellite geometry, no measured temperatures.
            </p>
            <nav aria-label="Model readings">
              <LiquidGlass {...GLASS.control} tone={isNight ? 'night' : 'light'} className="p-1">
                <ol className="flex items-center gap-0.5">
                  {STAGES.map((item, index) => {
                    const active = !heroVisible && index === stage
                    return (
                      <li key={item.key} className="relative">
                        {active && (
                          <motion.span
                            layoutId="reading-pill"
                            aria-hidden="true"
                            className={cn('absolute inset-0 rounded-full', isNight ? 'bg-night-text' : 'bg-ink')}
                            transition={reduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 380, damping: 34 }}
                          />
                        )}
                        <button
                          type="button"
                          onClick={() => jump(index)}
                          aria-current={active ? 'step' : undefined}
                          className={cn(
                            'relative flex min-h-[40px] items-center gap-2 rounded-full px-3.5 text-[13px] font-medium transition-colors',
                            active
                              ? isNight
                                ? 'text-night'
                                : 'text-paper'
                              : isNight
                                ? 'text-night-muted hover:text-night-text'
                                : 'text-ink-2 hover:text-ink',
                          )}
                        >
                          <span className="num text-xs opacity-70">{String(index + 1).padStart(2, '0')}</span>
                          {item.label}
                        </button>
                      </li>
                    )
                  })}
                </ol>
              </LiquidGlass>
            </nav>
          </div>
        </div>
      </div>
    </section>
  )
}

/** Mobile, tablet and reduced motion: same four readings, chosen with a control. */
function SteppedStory({ start, pending, error }) {
  const [stage, setStage] = useState(0)
  const progress = stage / 3
  const night = nightMix(progress) > 0.5

  return (
    <section className="px-4 pb-16 pt-28 sm:px-6" aria-label="Introduction">
      <div className="mx-auto max-w-3xl">
        <HeroCopy start={start} pending={pending} error={error} />
      </div>
      <figure className="mx-auto mt-12 max-w-3xl">
        <div
          className="relative aspect-[4/5] overflow-hidden rounded-[18px] transition-colors duration-700 sm:aspect-[4/3]"
          style={{ background: night ? '#0E1417' : '#DFE3E1' }}
          data-tone={night ? 'night' : undefined}
        >
          <HeroCity progress={progress} className="absolute inset-0" />
          <p className={cn('absolute left-4 top-4 text-xs', night ? 'text-night-muted' : 'text-ink-3')}>
            Illustrative model, not satellite data
          </p>
        </div>
        <div className="mt-4 overflow-x-auto pb-1">
          <Segmented
            ariaLabel="Model reading"
            items={STAGES.map((item, index) => ({ value: String(index), label: item.label }))}
            value={String(stage)}
            onValueChange={(value) => setStage(Number(value))}
          />
        </div>
        <figcaption className="mt-5" aria-live="polite">
          <h2 className="display-md">{STAGES[stage].title}</h2>
          <p className="mt-2 text-[15px] leading-relaxed text-ink-2">{STAGES[stage].body}</p>
          <StageLegend stage={stage} night={false} />
        </figcaption>
      </figure>
    </section>
  )
}

export default function LandingPage() {
  const reduceMotion = useReducedMotion()
  const desktop = useMediaQuery('(min-width: 1180px)')
  const pinned = desktop && !reduceMotion
  const { start, pending } = useStartAnalysis()
  const { error } = useAnalysis()
  useLenis(true)
  const [selectionMode, setSelectionMode] = useState('demo')
  const [city, setCity] = useState('Demo City')
  const [configureError, setConfigureError] = useState(null)
  const runStart = (selection) => {
    const chosen =
      selection && typeof selection === 'object' && ('mode' in selection || 'city' in selection)
        ? selection
        : { mode: selectionMode, city }
    return start(chosen)
  }

  const storyProps = useMemo(() => ({ start: runStart, pending, error }), [pending, error, selectionMode, city])

  return (
    <div className="relative">
      {pinned ? <PinnedStory {...storyProps} /> : <SteppedStory {...storyProps} />}
      <ProblemSection />
      <SignalsSection />
      <WorkspaceSection />
      <InterventionsSection />
      <MethodSection />

      <section data-tone="night" className="on-night bg-night text-night-text">
        <div className="mx-auto grid max-w-[1440px] gap-10 px-4 py-24 sm:px-6 lg:grid-cols-[1.2fr_1fr] lg:items-end lg:px-10 lg:py-32">
          <h2 className="display-lg max-w-[14ch] text-night-text">Open the demo and read the evidence yourself.</h2>
          <div>
            <p className="text-[1.0625rem] leading-relaxed text-night-muted">
              Six synthetic zones, scored live by the API. Every number on the dashboard comes from
              the response, with its source and limits beside it.
            </p>
            <div className="mt-8 max-w-md">
          <Segmented
            tone="night"
            ariaLabel="Analysis mode"
            items={[
              { value: 'demo', label: 'Demo' },
              { value: 'live', label: 'Real satellite' },
            ]}
            value={selectionMode}
            onValueChange={(value) => {
              setSelectionMode(value)
              setCity(value === 'live' ? 'Delhi' : 'Demo City')
              setConfigureError(null)
            }}
          />
          <label className="mt-4 block text-sm text-night-muted">
            Study area
            <input
              aria-label="Study area"
              value={city}
              onChange={(event) => {
                setCity(event.target.value)
                setConfigureError(null)
              }}
              className="mt-2 block h-12 w-full rounded-[10px] border border-night-line bg-white/5 px-3 text-[15px] text-night-text outline-none"
            />
          </label>
          <p className="mt-2 text-sm text-night-muted">
            {selectionMode === 'live'
              ? 'Delhi is the default. The backend geocodes the place and bounds the study area.'
              : 'Demo mode uses the built-in synthetic city.'}
          </p>
          {configureError && (
            <p role="alert" className="mt-3 text-sm text-red-200">
              {configureError}
            </p>
          )}
        </div>
        <div className="mt-8 flex flex-wrap gap-3">
              <GlassButton tone="light" size="lg" icon={ArrowRight} loading={pending} onClick={() => { runStart().catch((e) => setConfigureError(e?.message ?? 'Could not start the analysis.')) }}>
                {pending ? 'Running analysis' : selectionMode === 'live' ? 'Run satellite analysis' : 'Run the demo analysis'}
              </GlassButton>
              <Link to="/planner" className="btn btn-outline-night h-12 px-6 text-[15px]">
                Go to the cooling planner
              </Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  )
}
