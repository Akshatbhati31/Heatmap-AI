import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import Reveal from '../common/Reveal'
import { PRIORITY_META } from '../../utils/priority'

const BANDS = [
  { level: 'low', from: 0, to: 40 },
  { level: 'moderate', from: 40, to: 60 },
  { level: 'high', from: 60, to: 75 },
  { level: 'critical', from: 75, to: 100 },
]

export default function MethodSection() {
  return (
    <section className="border-t border-line bg-paper">
      <div className="mx-auto max-w-[1440px] px-4 py-20 sm:px-6 lg:px-10 lg:py-28">
        <Reveal className="grid gap-12 lg:grid-cols-[1fr_1fr] lg:gap-20">
          <div>
            <p className="kicker">Method</p>
            <h2 className="display-lg mt-4 max-w-[13ch] text-balance">A rule you can read, not a black box.</h2>
            <p className="lede mt-6">
              The score is a weighted, rule-based baseline. No trained model is used or claimed. If a
              model replaces it later, it will arrive with its training data, evaluation and a
              documented fallback.
            </p>
            <Link to="/methodology" className="btn btn-secondary mt-8">
              Read the full methodology
              <ArrowRight size={16} />
            </Link>
          </div>

          <div className="space-y-10">
            <div className="rounded-[14px] bg-ink p-6 text-paper sm:p-8">
              <p className="text-sm text-night-muted">Heat-priority score</p>
              <p className="num mt-3 text-[clamp(1.1rem,2.6vw,1.6rem)] leading-snug">
                score = round(100 × Σ w<sub>i</sub> · n<sub>i</sub>)
              </p>
              <p className="mt-4 text-sm leading-relaxed text-night-muted">
                n<sub>i</sub> is each measurement scaled to 0–1 over its published range, flipped
                where lower values mean hotter (NDVI, vegetation). w<sub>i</sub> are the weights
                0.35, 0.20, 0.15, 0.15 and 0.15.
              </p>
            </div>

            <div>
              <p className="text-sm font-semibold text-ink">Priority bands</p>
              <div className="mt-3 flex h-10 w-full overflow-hidden rounded-[8px]" aria-hidden="true">
                {BANDS.map((band) => (
                  <span
                    key={band.level}
                    style={{ flexGrow: band.to - band.from, flexBasis: 0, background: PRIORITY_META[band.level].mapColor }}
                  />
                ))}
              </div>
              <ul className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 sm:grid-cols-4">
                {BANDS.map((band) => (
                  <li key={band.level} className="text-sm">
                    <span className={`font-semibold ${PRIORITY_META[band.level].text}`}>
                      {PRIORITY_META[band.level].label}
                    </span>
                    <span className="num block text-xs text-ink-3">
                      {band.level === 'critical' ? '≥ 75' : band.level === 'low' ? '< 40' : `${band.from}–${band.to - 1}`}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  )
}
