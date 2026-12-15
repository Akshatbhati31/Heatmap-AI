import { motion, useReducedMotion } from 'framer-motion'

const STEPS = [
  'The geospatial service builds the synthetic demo grid',
  'The analysis service scores each zone with the published weights',
  'Drivers, ranked actions and explanations are attached',
]

/** Full-page loading state. Describes the pipeline; it does not fake progress. */
export default function LoadingState({ title = 'Running analysis', mode }) {
  const steps =
    mode === 'live'
      ? ['The geospatial service screens observed satellite scenes', ...STEPS.slice(1)]
      : STEPS
  const reduceMotion = useReducedMotion()
  return (
    <div className="page-shell grid min-h-[100svh] place-items-center pt-6">
      <div role="status" aria-live="polite" className="w-full max-w-md text-center">
        <svg viewBox="0 0 120 120" className="mx-auto h-24 w-24" aria-hidden="true">
          {[52, 38, 24].map((r, i) => (
            <motion.circle
              key={r}
              cx="60"
              cy="60"
              r={r}
              fill="none"
              stroke="#11181B"
              strokeWidth="1.5"
              initial={{ opacity: 0.15 }}
              animate={reduceMotion ? { opacity: 0.5 } : { opacity: [0.15, 0.9, 0.15] }}
              transition={{ duration: 1.8, repeat: Infinity, delay: i * 0.3, ease: 'easeInOut' }}
            />
          ))}
          <circle cx="60" cy="60" r="8" fill="#C8401F" />
        </svg>
        <h1 className="mt-6 text-2xl font-semibold" style={{ fontStretch: '110%' }}>
          {title}
        </h1>
        <p className="mt-2 text-sm text-ink-3">
          The first request can take up to a minute while the services wake.
        </p>
        <ol className="mx-auto mt-6 max-w-sm space-y-2 text-left">
          {steps.map((step, index) => (
            <li key={step} className="flex gap-3 text-sm text-ink-2">
              <span className="num mt-px text-xs text-ink-3">{String(index + 1).padStart(2, '0')}</span>
              {step}
            </li>
          ))}
        </ol>
      </div>
    </div>
  )
}
