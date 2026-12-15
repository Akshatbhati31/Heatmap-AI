import { useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import Reveal from '../common/Reveal'
import { METRIC_DEFINITIONS, SCORING_WEIGHTS } from '../../data/methodology'
import { cn } from '../../utils/cn'

// Weight entries map onto metric definitions (same order as the contract).
const DEF_BY_WEIGHT = {
  land_surface_temp_c: 'lst',
  ndvi: 'ndvi',
  ndbi: 'ndbi',
  vegetation_pct: 'vegetation_pct',
  built_up_pct: 'built_up_pct',
}

const SEGMENT_TONES = ['#11181B', '#384347', '#56636A', '#8A9497', '#B5BDBB']

export default function SignalsSection() {
  const [active, setActive] = useState(0)
  const reduceMotion = useReducedMotion()
  const weight = SCORING_WEIGHTS[active]
  const definition = METRIC_DEFINITIONS.find((item) => item.key === DEF_BY_WEIGHT[weight.key])

  return (
    <section className="border-t border-line bg-paper">
      <div className="mx-auto max-w-[1440px] px-4 py-20 sm:px-6 lg:px-10 lg:py-28">
        <Reveal className="grid gap-6 lg:grid-cols-[1fr_1fr] lg:items-end lg:gap-20">
          <div>
            <p className="kicker">Signals</p>
            <h2 className="display-lg mt-4 max-w-[15ch] text-balance">Five measurements, one transparent score.</h2>
          </div>
          <p className="lede">
            Each zone is described by five environmental measurements. Each is scaled to 0–1 over a
            published range, weighted and summed into a 0–100 heat-priority score. The weights below
            are the ones the API uses.
          </p>
        </Reveal>

        <Reveal delay={0.05} className="mt-14">
          <div role="tablist" aria-label="Scoring weights" className="flex w-full flex-col gap-1 sm:flex-row sm:gap-1">
            {SCORING_WEIGHTS.map((item, index) => {
              const selected = index === active
              return (
                <button
                  key={item.key}
                  type="button"
                  role="tab"
                  id={`weight-tab-${item.key}`}
                  aria-selected={selected}
                  aria-controls="weight-panel"
                  tabIndex={selected ? 0 : -1}
                  onClick={() => setActive(index)}
                  onMouseEnter={() => setActive(index)}
                  onKeyDown={(event) => {
                    const delta = event.key === 'ArrowRight' || event.key === 'ArrowDown' ? 1 : event.key === 'ArrowLeft' || event.key === 'ArrowUp' ? -1 : 0
                    if (!delta) return
                    event.preventDefault()
                    const next = (index + delta + SCORING_WEIGHTS.length) % SCORING_WEIGHTS.length
                    setActive(next)
                    document.getElementById(`weight-tab-${SCORING_WEIGHTS[next].key}`)?.focus()
                  }}
                  className="group relative text-left sm:min-w-0"
                  style={{ flexGrow: item.weight, flexBasis: 0 }}
                >
                  <motion.span
                    className="block h-14 rounded-[6px] sm:h-20"
                    style={{ background: SEGMENT_TONES[index] }}
                    animate={{ opacity: selected ? 1 : 0.32 }}
                    transition={{ duration: reduceMotion ? 0 : 0.25 }}
                  />
                  <span className={cn('absolute left-3 top-3 sm:left-4 sm:top-4', index >= 3 ? 'text-ink' : 'text-paper')}>
                    <span className="num block text-[22px] leading-none sm:text-[28px]">{item.weight}%</span>
                  </span>
                  <span
                    className={cn(
                      'mt-2 block truncate text-sm transition-colors',
                      selected ? 'font-semibold text-ink' : 'text-ink-3',
                    )}
                  >
                    {item.label}
                  </span>
                  <span className="num block truncate text-xs text-ink-3">{item.normalization}</span>
                </button>
              )
            })}
          </div>

          <div
            id="weight-panel"
            role="tabpanel"
            aria-labelledby={`weight-tab-${weight.key}`}
            className="mt-10 grid gap-8 border-t border-line pt-8 md:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]"
          >
            <div>
              <p className="num text-sm text-ink-3">{definition?.symbol}</p>
              <h3 className="mt-1 text-2xl font-semibold" style={{ fontStretch: '108%' }}>
                {definition?.label}
              </h3>
            </div>
            <div className="space-y-4 text-[15px] leading-relaxed text-ink-2">
              <p>{definition?.description}</p>
              <p className="border-l-2 border-ink pl-4 text-ink-3">{definition?.interpretation}</p>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  )
}
