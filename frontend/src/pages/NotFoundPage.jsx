import { ArrowLeft, Radar } from 'lucide-react'
import { Link } from 'react-router-dom'
import GlassCard from '../components/ui/GlassCard'

export default function NotFoundPage() {
  return (
    <div className="page-shell grid min-h-[70vh] place-items-center">
      <GlassCard className="relative w-full max-w-lg overflow-hidden p-8 text-center sm:p-12">
        <div className="scan-overlay" />
        <div className="relative">
          <span className="mx-auto grid h-14 w-14 place-items-center rounded-2xl border border-frost-300/20 bg-frost-400/[0.06] text-frost-300">
            <Radar size={24} />
          </span>
          <p className="mt-5 font-mono text-[10px] uppercase tracking-[0.2em] text-slate-600">
            Signal lost · 404
          </p>
          <h1 className="mt-2 text-3xl font-semibold">This coordinate is empty</h1>
          <p className="mt-3 text-sm leading-relaxed text-slate-500">
            The requested console route does not exist. Return to the overview or
            reopen the demo analysis.
          </p>
          <Link to="/" className="btn-primary mt-6">
            <ArrowLeft size={15} />
            Return to overview
          </Link>
        </div>
      </GlassCard>
    </div>
  )
}
