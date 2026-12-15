import { cn } from '../../utils/cn'
import { scoreContributions } from '../../utils/scoring'

const SEGMENT = {
  land_surface_temp_c: '#B42E1C',
  ndvi: '#3E7247',
  ndbi: '#56636A',
  vegetation_pct: '#7FA37A',
  built_up_pct: '#A9B2B0',
}

/**
 * Splits a zone's priority score into the points each metric contributes,
 * recomputed from the API's own scoring_config. Hidden when the config is
 * absent; flags a mismatch instead of hiding it.
 */
export default function ScoreComposition({ zone, config, className }) {
  const result = scoreContributions(zone, config)
  if (!result) return null
  const { parts, matchesApi } = result

  return (
    <figure className={cn('min-w-0', className)}>
      <div className="flex h-3 w-full overflow-hidden rounded-[3px] bg-plaster-3" role="img"
        aria-label={`Score composition: ${parts.map((p) => `${p.label} ${p.points.toFixed(1)} points`).join(', ')}`}
      >
        {parts.map((part) => (
          <span
            key={part.key}
            className="h-full border-r border-paper last:border-r-0"
            style={{ width: `${part.points}%`, background: SEGMENT[part.key] }}
          />
        ))}
      </div>
      <ul className="mt-3 grid grid-cols-1 gap-x-6 gap-y-1.5 sm:grid-cols-2 lg:grid-cols-1">
        {parts.map((part) => (
          <li key={part.key} className="flex items-center justify-between gap-2 text-[13px]">
            <span className="flex items-center gap-2 text-ink-2">
              <span className="h-2.5 w-2.5 rounded-[2px]" style={{ background: SEGMENT[part.key] }} aria-hidden="true" />
              {part.label}
            </span>
            <span className="num text-ink">
              {part.points.toFixed(1)}
              <span className="text-ink-3"> / {Math.round(part.weight * 100)}</span>
            </span>
          </li>
        ))}
      </ul>
      <figcaption className="mt-3 text-xs leading-relaxed text-ink-3">
        {matchesApi
          ? 'Points recomputed in the browser from the weights and ranges the API returned. They sum to the API score.'
          : 'The recomputed points do not match the API score. The API score is authoritative; the scoring config may have changed.'}
      </figcaption>
    </figure>
  )
}
