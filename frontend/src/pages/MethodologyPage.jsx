import { useEffect, useState } from 'react'
import { ArrowRight, ExternalLink } from 'lucide-react'
import { Link } from 'react-router-dom'
import {
  INTERVENTION_TRIGGERS,
  INTERVENTION_TYPES,
  LIMITATIONS,
  METRIC_DEFINITIONS,
  PIPELINE_STEPS,
  PRIORITY_LEVELS,
  SCORING_WEIGHTS,
} from '../data/methodology'
import { actionIcon } from '../components/common/actionIcons'
import { getPriorityMeta } from '../utils/priority'
import { cn } from '../utils/cn'

const TOC = [
  { id: 'pipeline', label: 'How it runs' },
  { id: 'scoring', label: 'The score' },
  { id: 'metrics', label: 'The five readings' },
  { id: 'actions', label: 'Action triggers' },
  { id: 'explanations', label: 'Explanations' },
  { id: 'data', label: 'The data' },
  { id: 'limits', label: 'Limitations' },
]

function useActiveSection(ids) {
  const [active, setActive] = useState(ids[0])
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries.filter((e) => e.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)
        if (visible[0]) setActive(visible[0].target.id)
      },
      { rootMargin: '-20% 0px -65% 0px' },
    )
    ids.forEach((id) => {
      const el = document.getElementById(id)
      if (el) observer.observe(el)
    })
    return () => observer.disconnect()
  }, [ids])
  return active
}

function Chapter({ id, number, title, children }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="scroll-mt-28 border-t border-line pt-10">
      <p className="num text-sm text-ink-3">{number}</p>
      <h2 id={`${id}-title`} className="display-md mt-2">{title}</h2>
      <div className="mt-6">{children}</div>
    </section>
  )
}

function Prose({ children, className }) {
  return <div className={cn('max-w-[68ch] space-y-4 text-[1.0625rem] leading-[1.7] text-ink-2', className)}>{children}</div>
}

function PipelineDiagram() {
  const steps = [...PIPELINE_STEPS].reverse()
  return (
    <figure className="plate overflow-x-auto p-5" aria-labelledby="pipeline-caption">
      <ol className="flex min-w-[640px] items-stretch gap-0">
        {steps.map((step, index) => (
          <li key={step.title} className="flex flex-1 items-stretch">
            <div className="flex-1 rounded-[12px] border border-line bg-paper p-4">
              <p className="num text-xs text-ink-3">:{step.port}</p>
              <p className="mt-1 text-base font-semibold text-ink">{step.title}</p>
              <p className="mt-2 text-sm leading-relaxed text-ink-2">{step.description}</p>
            </div>
            {index < steps.length - 1 && (
              <div className="flex w-14 shrink-0 flex-col items-center justify-center text-ink-3" aria-hidden="true">
                <span className="num text-2xs">HTTP</span>
                <ArrowRight size={18} />
              </div>
            )}
          </li>
        ))}
      </ol>
      <figcaption id="pipeline-caption" className="mt-4 text-sm text-ink-3">
        The browser calls only the analysis service. That service fetches zone data from the geospatial service,
        scores it and returns one analysis object.
      </figcaption>
    </figure>
  )
}

export default function MethodologyPage() {
  const active = useActiveSection(TOC.map((t) => t.id))

  return (
    <div className="page-shell">
      <header className="max-w-[60rem]">
        <p className="kicker">Methodology · scoring v1.0.0</p>
        <h1 className="display-xl mt-4 text-balance">What the numbers mean, and what they don&rsquo;t.</h1>
        <p className="lede mt-6">
          Heatmap AI is a screening and explanation layer. It is not a sensor, a causal model or an implementation
          plan. This page documents every reading, weight, threshold and fallback in the current build so any score
          can be checked by hand.
        </p>
      </header>

      <div className="mt-14 grid gap-12 lg:grid-cols-[200px_minmax(0,1fr)]">
        <nav aria-label="On this page" className="hidden lg:block">
          <ol className="sticky top-28 space-y-0.5 border-l border-line">
            {TOC.map((item, index) => (
              <li key={item.id}>
                <a
                  href={`#${item.id}`}
                  aria-current={active === item.id ? 'location' : undefined}
                  className={cn(
                    '-ml-px flex min-h-[36px] items-center gap-3 border-l-2 pl-4 text-sm transition-colors',
                    active === item.id ? 'border-ink font-medium text-ink' : 'border-transparent text-ink-3 hover:text-ink',
                  )}
                >
                  <span className="num text-xs text-ink-3">{String(index + 1).padStart(2, '0')}</span>
                  {item.label}
                </a>
              </li>
            ))}
          </ol>
        </nav>

        <div className="min-w-0 space-y-16">
          <Chapter id="pipeline" number="01" title="How it runs">
            <PipelineDiagram />
            <Prose className="mt-6">
              <p>
                The contract between the services is written down in <code className="num text-[0.9em] text-ink">API_CONTRACT.md</code>.
                Both backend services expose interactive OpenAPI docs when they run locally.
              </p>
            </Prose>
            {import.meta.env.DEV && (
              <div className="mt-5 flex flex-wrap gap-2">
                <a href="http://localhost:8000/docs" target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                  Analysis API docs
                  <ExternalLink size={14} aria-hidden="true" />
                  <span className="sr-only">(opens in a new tab)</span>
                </a>
                <a href="http://localhost:8001/docs" target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                  Geospatial API docs
                  <ExternalLink size={14} aria-hidden="true" />
                  <span className="sr-only">(opens in a new tab)</span>
                </a>
              </div>
            )}
          </Chapter>

          <Chapter id="scoring" number="02" title="The score">
            <Prose>
              <p>
                Each reading is rescaled to 0&ndash;1 across a fixed range, flipped where lower means hotter, multiplied
                by its weight, and summed. No model has been trained: there is no labelled dataset in this milestone,
                so the score is a transparent rule-based baseline.
              </p>
            </Prose>
            <p className="num mt-6 rounded-[12px] bg-ink px-5 py-4 text-[15px] text-paper">
              score = round(100 × Σ wᵢ · nᵢ), clipped to 0&ndash;100
            </p>

            <div className="mt-8 overflow-x-auto">
              <table className="w-full min-w-[560px] border-collapse text-left text-sm">
                <caption className="sr-only">Weights and normalisation ranges</caption>
                <thead>
                  <tr className="border-b border-ink text-ink">
                    <th scope="col" className="py-2.5 pr-4 font-semibold">Reading</th>
                    <th scope="col" className="py-2.5 pr-4 font-semibold">Weight</th>
                    <th scope="col" className="py-2.5 pr-4 font-semibold">Range and direction</th>
                  </tr>
                </thead>
                <tbody>
                  {SCORING_WEIGHTS.map((weight) => (
                    <tr key={weight.key} className="border-b border-line-soft">
                      <th scope="row" className="py-3 pr-4 font-medium text-ink">{weight.label}</th>
                      <td className="py-3 pr-4">
                        <span className="flex items-center gap-3">
                          <span className="num w-10 text-ink">{weight.weight}%</span>
                          <span className="h-2 rounded-[2px] bg-ink" style={{ width: weight.weight * 3 }} aria-hidden="true" />
                        </span>
                      </td>
                      <td className="num py-3 pr-4 text-ink-2">{weight.normalization}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <h3 className="mt-10 text-lg font-semibold">Priority bands</h3>
            <div className="mt-4 flex h-10 w-full overflow-hidden rounded-[6px]" role="img" aria-label="Priority bands: low 0 to 39, moderate 40 to 59, high 60 to 74, critical 75 to 100">
              {[...PRIORITY_LEVELS].reverse().map((band) => {
                const meta = getPriorityMeta(band.level)
                return (
                  <div
                    key={band.level}
                    className="flex items-center justify-between px-3 text-xs font-medium"
                    style={{ width: `${band.max - band.min + 1}%`, background: meta.mapColor, color: band.level === 'critical' ? '#F6F7F6' : '#11181B' }}
                  >
                    <span>{meta.label}</span>
                    <span className="num hidden sm:inline">{band.min}&ndash;{band.max}</span>
                  </div>
                )
              })}
            </div>
            <Prose className="mt-5">
              <p>
                The city priority is the mean of the zone scores. It is a relative screening signal across the zones in
                one analysis, not a measure of human heat exposure.
              </p>
            </Prose>
          </Chapter>

          <Chapter id="metrics" number="03" title="The five readings">
            <Prose>
              <p>Each reading answers a different question. None of them is air temperature.</p>
            </Prose>
            <dl className="mt-6 divide-y divide-line-soft border-y border-line-soft">
              {METRIC_DEFINITIONS.map((metric) => (
                <div key={metric.key} className="grid gap-x-8 gap-y-2 py-5 md:grid-cols-[220px_minmax(0,1fr)]">
                  <dt>
                    <span className="num block text-sm text-ink-3">{metric.symbol}</span>
                    <span className="mt-0.5 block font-semibold text-ink">{metric.label}</span>
                  </dt>
                  <dd className="max-w-[64ch] text-[15px] leading-relaxed text-ink-2">
                    <p>{metric.description}</p>
                    <p className="mt-2 text-ink-3">{metric.interpretation}</p>
                  </dd>
                </div>
              ))}
            </dl>
          </Chapter>

          <Chapter id="actions" number="04" title="Action triggers">
            <Prose>
              <p>
                A zone qualifies for an action only when its own readings cross that action&rsquo;s trigger. Qualifying
                actions are then ranked by a suitability score computed from the same readings.
              </p>
            </Prose>
            <div className="mt-6 overflow-x-auto">
              <table className="w-full min-w-[560px] border-collapse text-left text-sm">
                <caption className="sr-only">Cooling actions and the readings that trigger them</caption>
                <thead>
                  <tr className="border-b border-ink text-ink">
                    <th scope="col" className="py-2.5 pr-4 font-semibold">Action</th>
                    <th scope="col" className="py-2.5 pr-4 font-semibold">Triggered when</th>
                  </tr>
                </thead>
                <tbody>
                  {INTERVENTION_TRIGGERS.map((item) => {
                    const Icon = actionIcon(item.id)
                    return (
                      <tr key={item.id} className="border-b border-line-soft">
                        <th scope="row" className="py-3 pr-4 font-medium text-ink">
                          <span className="flex items-center gap-3">
                            <Icon size={16} className="text-cool" aria-hidden="true" />
                            {INTERVENTION_TYPES[item.id]?.label ?? item.id}
                          </span>
                        </th>
                        <td className="num py-3 pr-4 text-ink-2">{item.trigger}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            <p className="mt-6 max-w-[68ch] rounded-[12px] border border-dashed border-ink-3 px-5 py-4 text-[15px] leading-relaxed text-ink-2">
              Implementation complexity, cost, land availability and temperature reduction are not estimated. The API
              returns <code className="num text-ink">implementation_complexity: null</code> with a site-survey note
              rather than inventing a value, and the interface shows it as &ldquo;not estimated&rdquo;.
            </p>
          </Chapter>

          <Chapter id="explanations" number="05" title="Explanations">
            <Prose>
              <p>
                Drivers are threshold rules: a driver appears when a reading crosses a published screening threshold,
                with the reading quoted as evidence. They are not model attributions such as SHAP values.
              </p>
              <p>
                The written explanations come from fixed templates by default. If a Gemini API key and model are set
                on the server, Gemini is asked to explain the computed analysis. It is told not to invent observations,
                costs, cooling percentages or land availability, and scores and ranked actions stay rule-based either way.
              </p>
            </Prose>
            <ul className="mt-6 grid max-w-[68ch] gap-3 text-[15px] text-ink-2 sm:grid-cols-2">
              {[
                'The API key stays on the server and never reaches the browser.',
                'An invalid response or timeout falls back to the templates.',
                'A missing key or model falls back to the templates.',
                'Every explanation is labelled with its source in the interface.',
              ].map((item) => (
                <li key={item} className="flex gap-3">
                  <span className="mt-2.5 h-1.5 w-1.5 shrink-0 rounded-full bg-ink" aria-hidden="true" />
                  {item}
                </li>
              ))}
            </ul>
          </Chapter>

          <Chapter id="data" number="06" title="The data">
            <Prose>
              <p>
                The default geospatial provider generates six illustrative polygons with readings in a configurable test
                area. No Earth Engine credentials are needed, and no satellite result is fabricated: every zone is
                labelled <code className="num text-[0.9em] text-ink">synthetic_demo</code> and has no acquisition date.
              </p>
              <p>
                The provider sits behind an interface designed for real observations with acquisition dates and quality
                flags. Connecting one is future work and is not part of this build.
              </p>
            </Prose>
          </Chapter>

          <Chapter id="limits" number="07" title="Limitations">
            <ol className="max-w-[72ch] divide-y divide-line-soft border-y border-line-soft">
              {LIMITATIONS.map((limitation, index) => (
                <li key={limitation} className="grid grid-cols-[40px_minmax(0,1fr)] py-4 text-[15px] leading-relaxed text-ink-2">
                  <span className="num text-sm text-ink-3">{String(index + 1).padStart(2, '0')}</span>
                  {limitation}
                </li>
              ))}
            </ol>
          </Chapter>

          <div className="flex flex-col items-start justify-between gap-5 rounded-[14px] bg-ink p-7 sm:flex-row sm:items-center">
            <div>
              <p className="text-xl font-semibold text-paper">See the method applied</p>
              <p className="mt-1 text-sm text-night-muted">The demo analysis runs on synthetic data and needs no credentials.</p>
            </div>
            <div className="on-night flex flex-wrap gap-2">
              <Link to="/dashboard" className="btn btn-light">
                Open the dashboard
                <ArrowRight size={16} aria-hidden="true" />
              </Link>
              <Link to="/planner" className="btn btn-outline-night">Cooling planner</Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
