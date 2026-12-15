import { BrainCircuit, Loader2, Radar, Satellite } from 'lucide-react'
import GlassCard from './GlassCard'

const STEPS = [
  { icon: Satellite, label: 'Fetching demo geospatial measurements' },
  { icon: Radar, label: 'Scoring heat priority and drivers' },
  { icon: BrainCircuit, label: 'Ranking cooling interventions' },
]

export default function LoadingState() {
  return (
    <div className="page-shell" role="status" aria-live="polite">
      <div className="eyebrow">Analysis in progress</div>
      <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-3xl font-semibold sm:text-4xl">
            Scanning the demo grid
          </h1>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-slate-400">
            The console is calling the ML &amp; AI service, which is retrieving
            synthetic geospatial measurements from port 8001.
          </p>
        </div>
        <span className="chip w-fit">
          <Loader2 size={12} className="animate-spin" />
          Processing
        </span>
      </div>

      <div className="mt-8 grid gap-4 lg:grid-cols-[1.25fr_.75fr]">
        <GlassCard className="relative min-h-[500px] overflow-hidden">
          <div className="absolute inset-0 grid place-items-center">
            <div className="relative grid h-64 w-64 place-items-center">
              <div className="absolute inset-0 rounded-full border border-frost-300/10" />
              <div className="absolute inset-8 rounded-full border border-frost-300/10" />
              <div className="absolute inset-16 rounded-full border border-thermal-400/15" />
              <div className="absolute inset-0 animate-[spin_6s_linear_infinite] rounded-full border border-transparent border-t-frost-300/50" />
              <div className="absolute inset-10 rounded-full bg-frost-400/5 blur-2xl" />
              <Radar size={38} className="text-frost-300/80" strokeWidth={1.2} />
            </div>
          </div>
          <div className="absolute inset-x-0 bottom-0 h-32 bg-gradient-to-t from-ink-950 to-transparent" />
        </GlassCard>

        <div className="space-y-4">
          {STEPS.map((step, index) => {
            const Icon = step.icon
            return (
              <GlassCard key={step.label} className="flex items-center gap-4 p-5">
                <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-white/10 bg-white/[0.03] text-frost-300">
                  <Icon size={17} strokeWidth={1.6} />
                </span>
                <div>
                  <p className="font-mono text-[9px] uppercase tracking-[0.2em] text-slate-600">
                    Step 0{index + 1}
                  </p>
                  <p className="mt-1 text-sm text-slate-300">{step.label}</p>
                </div>
                <span className="ml-auto h-1.5 w-1.5 animate-pulse rounded-full bg-frost-400" />
              </GlassCard>
            )
          })}
          <GlassCard className="p-5">
            <p className="data-label">Pipeline</p>
            <p className="mt-2 font-mono text-[11px] leading-relaxed text-slate-500">
              ML API :8000 → Geospatial API :8001 → ML scoring → frontend
            </p>
          </GlassCard>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-4 md:grid-cols-5">
        {Array.from({ length: 5 }).map((_, index) => (
          <div key={index} className="skeleton h-32 rounded-2xl" />
        ))}
      </div>
    </div>
  )
}
