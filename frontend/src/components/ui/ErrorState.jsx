import { Loader2, RotateCcw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { API_BASE_URL } from '../../services/api'

/**
 * Analysis failure. Shows the API's own message and a retry. It never
 * substitutes fabricated results.
 */
export default function ErrorState({ message, onRetry, retrying = false }) {
  return (
    <div className="page-shell grid min-h-[70vh] place-items-center pt-6">
      <div role="alert" className="w-full max-w-xl">
        <div className="flex items-center gap-3">
          <span className="grid h-10 w-10 place-items-center rounded-full border border-heat-critical text-heat-ink-critical">
            <span className="h-2 w-2 rounded-full bg-heat-critical" />
          </span>
          <p className="kicker">Analysis unavailable</p>
        </div>
        <h1 className="mt-5 display-md">The analysis service did not answer.</h1>
        <p className="mt-4 rounded-[10px] border border-line bg-paper p-4 font-mono text-[13px] leading-relaxed text-ink-2">
          {message}
        </p>
        <p className="mt-4 text-sm leading-relaxed text-ink-3">
          No results are shown until a real response arrives.
          {import.meta.env.DEV && (
            <>
              {' '}Check that the analysis API is reachable at <span className="num text-ink-2">{API_BASE_URL}</span>{' '}
              and that it can reach the geospatial service on port 8001.
            </>
          )}
        </p>
        <div className="mt-6 flex flex-wrap gap-2">
          {onRetry && (
            <button type="button" onClick={onRetry} disabled={retrying} className="btn btn-primary">
              {retrying ? <Loader2 size={16} className="animate-spin" /> : <RotateCcw size={16} />}
              {retrying ? 'Retrying' : 'Retry analysis'}
            </button>
          )}
          <Link to="/methodology" className="btn btn-secondary">
            Read the methodology
          </Link>
        </div>
      </div>
    </div>
  )
}
