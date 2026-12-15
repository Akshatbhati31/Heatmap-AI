import { lazy, Suspense, useEffect } from 'react'
import { ArrowLeft, ArrowRight, MapPinned } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import MetricScales from '../components/analysis/MetricScales'
import DriverList from '../components/analysis/DriverList'
import InsightNote from '../components/analysis/InsightNote'
import ScoreComposition from '../components/analysis/ScoreComposition'
import RecommendationCard from '../components/planner/RecommendationCard'
import PriorityBadge from '../components/ui/PriorityBadge'
import ScoreDial from '../components/ui/ScoreDial'
import ErrorState from '../components/ui/ErrorState'
import LoadingState from '../components/ui/LoadingState'
import EmptyState from '../components/ui/EmptyState'
import { useAnalysis } from '../hooks/useAnalysis'
import { formatDateTime, formatTemp } from '../utils/format'

const ZoneLocator = lazy(() => import('../components/analysis/ZoneLocator'))

function Section({ id, title, note, children, className }) {
  return (
    <section aria-labelledby={id} className={className}>
      <div className="mb-5 flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 border-b border-line pb-3">
        <h2 id={id} className="text-xl font-semibold">{title}</h2>
        {note && <p className="text-sm text-ink-3">{note}</p>}
      </div>
      {children}
    </section>
  )
}

export default function NeighborhoodPage() {
  const { zoneId } = useParams()
  const { analysis, status, error, ensureAnalysis, refresh } = useAnalysis()

  useEffect(() => {
    if (!analysis && status === 'idle') ensureAnalysis()
  }, [analysis, status, ensureAnalysis])

  if (!analysis && error) {
    return <ErrorState message={error} onRetry={() => refresh()} retrying={status === 'loading'} />
  }
  if (!analysis) return <LoadingState />

  const zone = analysis.zones.find((item) => item.id === zoneId)
  if (!zone) {
    return (
      <div className="page-shell">
        <EmptyState
          title="Zone not found"
          description={`There is no zone "${zoneId}" in the current demo analysis. Zone IDs can change when the analysis is regenerated.`}
          action={
            <Link to="/dashboard" className="btn btn-primary">
              Back to the dashboard
            </Link>
          }
        />
      </div>
    )
  }

  const rank = [...analysis.zones].sort((a, b) => b.priority_score - a.priority_score).findIndex((z) => z.id === zone.id) + 1

  return (
    <article className="page-shell">
      <nav aria-label="Breadcrumb" className="flex flex-wrap items-center justify-between gap-3">
        <Link to={`/dashboard?zone=${zone.id}`} className="btn btn-quiet btn-sm -ml-3">
          <ArrowLeft size={15} aria-hidden="true" />
          Dashboard
        </Link>
        {zone.is_synthetic === false ? (
              <span>Satellite-observed zone</span>
            ) : (
              <span className="tag-synthetic">Synthetic demo zone</span>
            )}
      </nav>

      <header className="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] lg:items-end">
        <div>
          <p className="kicker">
            Zone report · {zone.id} · rank {rank} of {analysis.zones.length}
          </p>
          <h1 className="display-xl mt-4 max-w-[14ch] text-balance">{zone.name}</h1>
          <div className="mt-6 flex flex-wrap items-center gap-x-8 gap-y-4">
            <ScoreDial score={zone.priority_score} level={zone.priority_level} size={104} />
            <div>
              <PriorityBadge level={zone.priority_level} />
              <p className="num mt-2 text-[28px] font-medium leading-none text-ink">
                {formatTemp(zone.metrics.land_surface_temp_c)}
              </p>
              <p className="mt-1 text-sm text-ink-3">Land-surface temperature, not air temperature</p>
            </div>
          </div>
          <div className="mt-7 flex flex-wrap gap-2">
            <Link to={`/planner?zone=${zone.id}`} className="btn btn-primary">
              Plan actions for this zone
              <ArrowRight size={16} aria-hidden="true" />
            </Link>
            <Link to={`/dashboard?zone=${zone.id}`} className="btn btn-secondary">
              <MapPinned size={16} aria-hidden="true" />
              View on the map
            </Link>
          </div>
        </div>
        <Suspense fallback={<div className="skeleton aspect-[4/3] w-full rounded-[14px]" />}>
          <ZoneLocator zones={analysis.zones} zoneId={zone.id} />
        </Suspense>
      </header>

      <div className="mt-16 grid gap-x-12 gap-y-14 lg:grid-cols-2">
        <Section id="readings" title="Readings" note="Each metric on the range the score uses">
          <MetricScales metrics={zone.metrics} ranges={analysis.scoring_config?.normalization} />
        </Section>

        <Section id="composition" title="How the score adds up" note={`${zone.priority_score} of 100 points`}>
          {analysis.scoring_config ? (
            <ScoreComposition zone={zone} config={analysis.scoring_config} />
          ) : (
            <p className="text-sm text-ink-3">The API did not return a scoring config, so the breakdown is unavailable.</p>
          )}
          <p className="mt-5 text-sm leading-relaxed text-ink-2">
            The score is a weighted sum of normalised readings ({analysis.scoring_config?.method ?? 'rule-based'},
            version {analysis.scoring_config?.version ?? 'unknown'}). It is a screening heuristic, not a trained model.{' '}
            <Link to="/methodology#scoring" className="link">See the method</Link>
          </p>
        </Section>

        <Section id="drivers" title="What drives the heat" note="Screening thresholds the zone crossed">
          <DriverList drivers={zone.drivers} />
        </Section>

        <Section id="explanation" title="Explanation">
          <InsightNote text={zone.ai_insight} source={zone.insight_source} />
          <dl className="mt-8 grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-3 text-sm">
            <dt className="text-ink-3">Data source</dt>
            <dd className="text-ink">{zone.data_source}</dd>
            <dt className="text-ink-3">Acquisition date</dt>
            <dd className="text-ink">
              {zone.acquisition_date
                ? formatDateTime(zone.acquisition_date)
                : zone.is_synthetic === false
                  ? 'Not reported by provider'
                  : 'Not applicable, synthetic demo data'}
            </dd>
            <dt className="text-ink-3">Quality label</dt>
            <dd className="num text-ink">{zone.data_quality}</dd>
            <dt className="text-ink-3">Analysis</dt>
            <dd className="num text-ink">{analysis.analysis_id}</dd>
          </dl>
          <p className="mt-6 rounded-[10px] border border-dashed border-ink-3 px-4 py-3 text-sm leading-relaxed text-ink-2">
            {analysis.disclaimer}
          </p>
        </Section>
      </div>

      <Section
        id="actions"
        title="Candidate cooling actions"
        note="Ranked by the zone's own readings. Not costed, not modelled, not field-checked."
        className="mt-16"
      >
        <ol className="grid gap-4 lg:grid-cols-2">
          {zone.recommendations.map((item) => (
            <li key={item.id} className="flex">
              <RecommendationCard item={item} className="w-full" />
            </li>
          ))}
        </ol>
      </Section>

      <div className="mt-12 flex flex-wrap items-center justify-between gap-4 rounded-[14px] bg-ink px-6 py-6 text-paper on-night">
        <p className="max-w-[52ch] text-[15px] leading-relaxed text-night-text">
          Shortlist the actions worth a site survey and export them with this zone&rsquo;s evidence.
        </p>
        <Link to={`/planner?zone=${zone.id}`} className="btn btn-light">
          Open the cooling planner
          <ArrowRight size={16} aria-hidden="true" />
        </Link>
      </div>
    </article>
  )
}
