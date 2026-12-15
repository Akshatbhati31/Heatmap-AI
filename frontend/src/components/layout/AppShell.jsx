import { useEffect, useState } from 'react'
import {
  AnimatePresence,
  motion,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
} from 'framer-motion'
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
    'relative rounded-full px-3.5 py-2 text-[13px] font-medium transition-colors',
    isActive ? 'text-white' : 'text-slate-400 hover:text-slate-100',
  )
}

export default function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const [hidden, setHidden] = useState(false)
  const [shrunk, setShrunk] = useState(false)
  const location = useLocation()
  const reduceMotion = useReducedMotion()
  const { scrollY } = useScroll()

  useMotionValueEvent(scrollY, 'change', (latest) => {
    const previous = scrollY.getPrevious() ?? latest
    const delta = latest - previous
    setShrunk(latest > 120)
    if (reduceMotion || latest < 48) {
      setHidden(false)
      return
    }
    if (delta > 0) setHidden(true)
    else if (delta < 0) setHidden(false)
  })

  useEffect(() => {
    setMobileOpen(false)
    window.scrollTo({ top: 0, behavior: 'auto' })
  }, [location.pathname])

  const concealed = hidden && !mobileOpen

  return (
    <div className="app-shell">
      <a href="#main" className="skip-link">
        Skip to content
      </a>

      <AmbientBackground />

      <motion.header
        initial={false}
        animate={{ y: concealed ? -96 : 0, opacity: concealed ? 0 : 1 }}
        transition={reduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 320, damping: 34 }}
        style={concealed ? { pointerEvents: 'none' } : undefined}
        className="fixed inset-x-0 top-4 z-[900] mx-auto flex w-[min(1240px,calc(100%-1.25rem))] flex-col items-center sm:top-5"
      >
        <div
          className={cn(
            'glass-float flex w-full items-center justify-between gap-3 rounded-full transition-[padding] duration-300',
            shrunk ? 'px-2.5 py-1.5' : 'px-3 py-2 sm:px-4',
          )}
        >
          <Brand compact />

          <nav className="hidden items-center gap-0.5 lg:flex" aria-label="Primary">
            {NAV_ITEMS.map((item) => (
              <NavLink key={item.to} to={item.to} end={item.end} className={navClass}>
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <motion.span
                        layoutId="nav-active-pill"
                        aria-hidden="true"
                        className="absolute inset-0 rounded-full border border-white/[0.07] bg-white/[0.06]"
                        transition={{ type: 'spring', stiffness: 380, damping: 32 }}
                      />
                    )}
                    <span className="relative z-10">{item.label}</span>
                  </>
                )}
              </NavLink>
            ))}
          </nav>

          <div className="hidden items-center gap-2 lg:flex">
            <span className="mr-1 inline-flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-[0.16em] text-slate-500">
              <span className="h-1.5 w-1.5 rounded-full bg-frost-500" aria-hidden="true" />
              Demo grid
            </span>
            <Link
              to="/dashboard"
              className="btn-primary !px-4 !py-2 text-xs shadow-none"
            >
              Open dashboard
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
              transition={{ duration: 0.24, ease: [0.16, 1, 0.3, 1] }}
              className="w-full overflow-hidden lg:hidden"
            >
              <nav
                aria-label="Mobile"
                className="glass-float mt-2 flex flex-col gap-0.5 rounded-2xl p-2"
              >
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
                <Link to="/dashboard" className="btn-primary mt-1.5">
                  Open dashboard
                  <ArrowUpRight size={15} />
                </Link>
              </nav>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.header>

      <main id="main" className="relative z-10 min-h-[calc(100vh-72px)] pt-[88px]">
        <Outlet />
      </main>

      <footer className="relative z-10 border-t border-white/[0.06]">
        <div className="mx-auto max-w-[1240px] px-4 py-10 sm:px-6 lg:px-8">
          <div className="flex flex-col gap-8 md:flex-row md:items-start md:justify-between">
            <div className="max-w-sm">
              <Brand compact />
              <p className="mt-3 text-sm leading-relaxed text-slate-500">
                Urban heat screening and cooling action planning across three
                independent services. Understand the heat. Engineer the cool.
              </p>
            </div>

            <div className="flex flex-wrap gap-x-12 gap-y-6">
              <div>
                <p className="data-label">Navigate</p>
                <ul className="mt-3 space-y-2 text-[13px]">
                  {NAV_ITEMS.map((item) => (
                    <li key={item.to}>
                      <Link
                        to={item.to}
                        className="text-slate-500 transition-colors hover:text-frost-300"
                      >
                        {item.label}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="data-label">Services</p>
                <ul className="mt-3 space-y-2 font-mono text-[11px] text-slate-500">
                  <li>console :5173</li>
                  <li>ml-ai :8000</li>
                  <li>geospatial :8001</li>
                </ul>
              </div>
            </div>
          </div>

          <div className="mt-8 flex flex-col gap-2 border-t border-white/[0.05] pt-5">
            <p className="text-[11px] leading-relaxed text-slate-600">
              Demo dataset is synthetic and illustrative, not satellite-observed.
              Land-surface temperature is not air temperature. Results are not
              decision-grade. Gemini is optional; deterministic fallbacks are always
              available.
            </p>
            <p className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-700">
              HEATMAP AI · {new Date().getFullYear()} · Urban climate intelligence
            </p>
          </div>
        </div>
      </footer>
    </div>
  )
}
