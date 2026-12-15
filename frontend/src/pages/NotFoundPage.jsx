import { ArrowLeft } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'

/** Contour map with a missing survey square: the route is off the map. */
function OffTheMap() {
  return (
    <svg viewBox="0 0 320 200" className="h-auto w-full max-w-[420px] overflow-hidden rounded-[12px]" aria-hidden="true">
      <rect x="0.5" y="0.5" width="319" height="199" rx="12" fill="#F6F7F6" stroke="#C9D0CE" />
      {[0, 1, 2, 3, 4, 5].map((i) => (
        <path
          key={i}
          d={`M-10 ${40 + i * 26} C 60 ${20 + i * 26}, 120 ${70 + i * 22}, 190 ${46 + i * 26} S 300 ${30 + i * 28}, 340 ${50 + i * 24}`}
          fill="none"
          stroke="#B9C1BF"
          strokeWidth="1"
        />
      ))}
      {[40, 120, 200, 280].map((x) => (
        <line key={x} x1={x} y1="0" x2={x} y2="200" stroke="#DAE0DE" />
      ))}
      {[50, 100, 150].map((y) => (
        <line key={y} x1="0" y1={y} x2="320" y2={y} stroke="#DAE0DE" />
      ))}
      <rect x="120" y="50" width="80" height="50" fill="#E8EBE9" stroke="#11181B" strokeDasharray="5 4" />
      <text x="160" y="80" textAnchor="middle" fontFamily="IBM Plex Mono, monospace" fontSize="14" fill="#11181B">404</text>
      <circle cx="252" cy="132" r="5" fill="#C8401F" />
      <circle cx="252" cy="132" r="11" fill="none" stroke="#C8401F" strokeOpacity="0.4" />
    </svg>
  )
}

export default function NotFoundPage() {
  const { pathname } = useLocation()
  return (
    <div className="page-shell grid min-h-[78vh] items-center gap-12 lg:grid-cols-2">
      <div className="min-w-0">
        <p className="kicker">Error 404</p>
        <h1 className="display-lg mt-4 text-balance">This page is off the map.</h1>
        <p className="lede mt-5">
          Nothing lives at <code className="num break-all rounded bg-plaster-2 px-1.5 py-0.5 text-[0.9em] text-ink">{pathname}</code>.
          Zone links change when the demo analysis is regenerated, so an old link may point to a zone that no longer exists.
        </p>
        <div className="mt-8 flex flex-wrap gap-2">
          <Link to="/" className="btn btn-primary">
            <ArrowLeft size={16} aria-hidden="true" />
            Back to the overview
          </Link>
          <Link to="/dashboard" className="btn btn-secondary">Open the dashboard</Link>
        </div>
      </div>
      <div className="min-w-0">
        <OffTheMap />
      </div>
    </div>
  )
}
