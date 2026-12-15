import { AlertTriangle, ArrowRight, Loader2, RefreshCw, Terminal } from 'lucide-react'
import { Link } from 'react-router-dom'
import { API_BASE_URL } from '../../services/api'
import GlassCard from './GlassCard'

export default function ErrorState({ message, onRetry, retrying = false }) {
  return (
    <div className="page-shell">
      <GlassCard className="mx-auto max-w-3xl p-7 sm:p-9">
        <div className="flex flex-col gap-6 sm:flex-row sm:items-start">
          <span className="grid h-12 w-12 shrink-0 place-items-center rounded-2xl border border-amber-300/20 bg-amber-400/10 text-amber-200">
            <AlertTriangle size={22} />
          </span>
          <div className="min-w-0 flex-1">
            <div className="eyebrow">Connection check</div>
            <h1 className="mt-3 text-2xl font-semibold sm:text-3xl">
              The analysis pipeline did not respond
            </h1>
            <p className="mt-3 text-sm leading-relaxed text-slate-400">{message}</p>

            <div className="mt-6 flex flex-wrap gap-3">
              <button
                type="button"
                onClick={onRetry}
                disabled={retrying}
                className="btn-primary disabled:cursor-wait disabled:opacity-70"
              >
                {retrying ? (
                  <Loader2 size={15} className="animate-spin" />
                ) : (
                  <RefreshCw size={15} />
                )}
                {retrying ? 'Retrying' : 'Retry analysis'}
              </button>
              <Link to="/methodology" className="btn-secondary">
                Read methodology
                <ArrowRight size={15} />
              </Link>
            </div>

            <details className="group mt-7 rounded-xl border border-white/[0.07] bg-ink-950/40 p-4">
              <summary className="flex cursor-pointer list-none items-center gap-2 font-mono text-[10px] uppercase tracking-[0.16em] text-slate-500 transition hover:text-slate-300">
                <Terminal size={13} />
                Local startup checklist
              </summary>
              <div className="mt-4 space-y-3 font-mono text-[11px] leading-relaxed text-slate-500">
                <p>
                  ML API expected at{' '}
                  <span className="text-frost-300">{API_BASE_URL}</span>
                </p>
                <pre className="overflow-x-auto rounded-lg bg-black/30 p-3 text-slate-400">
{`cd geospatial
venv\\Scripts\\activate
uvicorn app.main:app --reload --port 8001

cd ml-ai
venv\\Scripts\\activate
uvicorn app.main:app --reload --port 8000`}
                </pre>
                <p>
                  Demo mode only. No live satellite data is configured in this
                  milestone.
                </p>
              </div>
            </details>
          </div>
        </div>
      </GlassCard>
    </div>
  )
}
