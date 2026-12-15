import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { ArrowUpRight, Menu, X } from 'lucide-react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import Brand from '../common/Brand'
import AmbientBackground from '../common/AmbientBackground'
import { cn } from '../../utils/cn'

const NAV_ITEMS = [
  { to: '/', label: 'Overview', end: true },
  { to: '/dashboard', label: 'Dashboard' },
  { to: '/planner', label: 'Cooling planner' },
  { to: '/methodology', label: 'Methodology' },
]

function navClass({ isActive }) {
  return cn(
    'relative rounded-lg px-3 py-2 text-[13px] font-medium transition',
    isActive
      ? 'text-white'
      : 'text-slate-400 hover:bg-white/[0.04] hover:text-slate-100',
  )
}

export default function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()

  useEffect(() => {
    setMobileOpen(false)
    window.scrollTo({ top: 0, behavior: 'auto' })
  }, [location.pathname])

  return (
    <div className="app-shell">
      <AmbientBackground />

      <header className="sticky top-0 z-50 border-b border-white/[0.06] bg-ink-950/70 backdrop-blur-2xl">
        <div className="mx-auto flex h-[72px] max-w-[1500px] items-center justify-between gap-6 px-4 sm:px-6 lg:px-8">
          <Brand />

          <nav className="hidden items-center gap-1 lg:flex" aria-label="Primary">
            {NAV_ITEMS.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end} className={navClass}>
                {({ isActive }) => (
                  <>
                    {item.label}
                    {isActive && (
                      <motion.span
                        layoutId="nav-active"
                        className="absolute inset-x-2 -bottom-[9px] h-px bg-gradient-to-r from-transparent via-frost-300/80 to-transparent"
                        transition={{ type: 'spring', stiffness: 350, damping: 30 }}
                      />
                    )}
                  </>
                )}
              </NavLink>
            ))}
          </nav>

          <div className="hidden items-center gap-3 sm:flex">
            <span className="chip">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,.8)]" />
              Demo grid
            </span>
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-1.5 rounded-lg border border-frost-300/25 bg-frost-400/[0.07] px-3.5 py-2 font-display text-xs font-medium text-frost-300 transition hover:border-frost-300/40 hover:bg-frost-400/[0.12] hover:text-white"
            >
              Launch console
              <ArrowUpRight size={14} />
            </Link>
          </div>

          <button
            type="button"
            className="icon-button lg:hidden"
            aria-expanded={mobileOpen}
            aria-controls="mobile-navigation"
            aria-label={mobileOpen ? 'Close navigation' : 'Open navigation'}
            onClick={() => setMobileOpen((value) => !value)}
          >
            {mobileOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
        </div>

        <AnimatePresence>
          {mobileOpen && (
            <motion.div
              id="mobile-navigation"
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.25, ease: 'easeOut' }}
              className="overflow-hidden border-t border-white/[0.06] bg-ink-950/95 lg:hidden"
            >
              <nav className="mx-auto flex max-w-[1500px] flex-col gap-1 px-4 py-4" aria-label="Mobile">
                {NAV_ITEMS.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) =>
                      cn(
                        'rounded-xl px-4 py-3 text-sm transition',
                        isActive
                          ? 'bg-white/[0.06] text-white'
                          : 'text-slate-400 hover:bg-white/[0.04] hover:text-white',
                      )
                    }
                  >
                    {item.label}
                  </NavLink>
                ))}
                <Link to="/dashboard" className="btn-primary mt-2">
                  Launch console
                  <ArrowUpRight size={15} />
                </Link>
              </nav>
            </motion.div>
          )}
        </AnimatePresence>
      </header>

      <main className="relative z-10 min-h-[calc(100vh-72px)]">
        <Outlet />
      </main>

      <footer className="relative z-10 border-t border-white/[0.06] bg-ink-950/50">
        <div className="mx-auto max-w-[1500px] px-4 py-10 sm:px-6 lg:px-8">
          <div className="grid gap-8 lg:grid-cols-[1.3fr_.7fr_.7fr]">
            <div>
              <Brand compact />
              <p className="mt-4 max-w-sm text-sm leading-relaxed text-slate-500">
                Understand the heat. Engineer the cool. An integrated urban heat
                screening and cooling action prototype built across three
                independent services.
              </p>
            </div>

            <div>
              <p className="data-label">System</p>
              <ul className="mt-3 space-y-2 text-xs text-slate-500">
                <li>Console · 5173</li>
                <li>ML &amp; AI · 8000</li>
                <li>Geospatial · 8001</li>
              </ul>
            </div>

            <div>
              <p className="data-label">Navigate</p>
              <ul className="mt-3 space-y-2 text-xs">
                {NAV_ITEMS.slice(1).map((item) => (
                  <li key={item.to}>
                    <Link
                      to={item.to}
                      className="text-slate-500 transition hover:text-frost-300"
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          <div className="mt-8 border-t border-white/[0.05] pt-5">
            <p className="text-[11px] leading-relaxed text-slate-600">
              Demo dataset is synthetic and illustrative, not satellite-observed.
              Land-surface temperature is not air temperature. Results are not
              decision-grade. Gemini is optional; deterministic fallbacks are always
              available.
            </p>
            <p className="mt-3 font-mono text-[9px] uppercase tracking-[0.16em] text-slate-700">
              HEATMAP AI · {new Date().getFullYear()} · Urban climate intelligence
            </p>
          </div>
        </div>
      </footer>
    </div>
  )
}
