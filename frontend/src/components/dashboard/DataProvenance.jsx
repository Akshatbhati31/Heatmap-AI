import { Clock, Database, Fingerprint, Info, Sparkles } from 'lucide-react'
import { useState } from 'react'
import GlassCard from '../ui/GlassCard'
import { formatDateTime } from '../../utils/format'
import { parseProvenance } from '../../utils/liveAnalysis'

export default function DataProvenance({ analysis, restored = false }) {
  const provenance = parseProvenance(analysis)
  const [open, setOpen] = useState(false)
  const aiLabel =
    analysis.ai?.status === 'used'
      ? `Gemini · ${analysis.ai.model ?? 'configured'}`
      : analysis.ai?.status === 'fallback'
        ? 'Deterministic fallback'
        : 'Deterministic explanations'

  return (
    <GlassCard className="p-4">
      <div className="flex flex-col gap-4 xl:flex-row xl:items-center xl:justify-between">
        <div className="flex min-w-0 flex-wrap items-center gap-x-5 gap-y-3">
          <span className="chip border-emerald-300/20 bg-emerald-400/[0.06] text-emerald-200">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
            Synthetic demo
          </span>

          <div className="flex min-w-0 items-center gap-2">
            <Database size={13} className="shrink-0 text-slate-600" />
            <div className="min-w-0">
              <p className="data-label">Source</p>
              <p className="max-w-[360px] truncate text-[11px] text-slate-400" title={analysis.data_source}>
                {analysis.data_source}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Clock size={13} className="shrink-0 text-slate-600" />
            <div>
              <p className="data-label">Generated</p>
              <p className="text-[11px] text-slate-400">{formatDateTime(analysis.generated_at)}</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Sparkles size={13} className="shrink-0 text-slate-600" />
            <div>
              <p className="data-label">Explanations</p>
              <p className="text-[11px] text-slate-400">{aiLabel}</p>
            </div>
          </div>

          <div className="hidden items-center gap-2 2xl:flex">
            <Fingerprint size={13} className="shrink-0 text-slate-600" />
            <div>
              <p className="data-label">Analysis ID</p>
              <p className="font-mono text-[10px] text-slate-500">{analysis.analysis_id}</p>
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={() => setOpen((value) => !value)}
          aria-expanded={open}
          className="flex shrink-0 items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.14em] text-slate-500 transition hover:text-frost-300"
        >
          <Info size={12} />
          Provenance &amp; limits
        </button>
      </div>

      {open && (
        <div className="mt-3 border-t border-white/[0.06] pt-3">
          <p className="max-w-4xl text-[11px] leading-relaxed text-slate-400">{analysis.disclaimer}</p>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 font-mono text-[9px] uppercase tracking-[0.12em] text-slate-600">
            <span>Mode · {analysis.data_mode}</span>
            {analysis.test_area?.name && <span>Area · {analysis.test_area.name}</span>}
            <span>
                Quality ·{' '}
                {analysis.zones?.[0]?.data_quality ??
                  (provenance.isSynthetic ? 'synthetic_demo' : analysis.data_mode)}
              </span>
            <span>Analysis · {analysis.analysis_id}</span>
          </div>
          {provenance.rows.length > 0 && (
            <dl className="mt-3 grid gap-x-6 gap-y-1 text-[11px] sm:grid-cols-2">
              {provenance.rows.map((row) => (
                <div key={row.label} className="flex gap-2">
                  <dt className="shrink-0 text-slate-500">{row.label}</dt>
                  <dd className="min-w-0 truncate text-slate-300" title={row.value}>{row.value}</dd>
                </div>
              ))}
            </dl>
          )}
          {restored && (
            <p className="mt-2 text-[11px] text-slate-400">Restored from previous session — refresh to update.</p>
          )}
        </div>
      )}
    </GlassCard>
  )
}
