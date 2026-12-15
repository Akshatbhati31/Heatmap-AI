import { Suspense, useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion, useMotionValueEvent, useReducedMotion, useScroll } from 'framer-motion'
import { ArrowRight, Menu, X } from 'lucide-react'
import { Link, Outlet, useLocation } from 'react-router-dom'
import Brand, { BrandMark } from '../common/Brand'
import LiquidGlass from '../ui/LiquidGlass'
import GlassButton from '../ui/GlassButton'
import { cn } from '../../utils/cn'

function RouteFallback() {
  return (
    <div className="page-shell min-h-[100svh]" role="status" aria-label="Loading page">
      <div className="skeleton h-10 w-64" />
      <div className="skeleton mt-4 h-5 w-96 max-w-full" />
      <div className="skeleton mt-10 h-[420px] w-full rounded-[14px]" />
    </div>
  )
}

const NAV_ITEMS = [
  { to: '/', label: 'Overview', end: true },
  { to: '/dashboard', label: 'Dashboard', match: ['/analysis/'] },
  { to: '/planner', label: 'Cooling planner' },
  { to: '/methodology', label: 'Methodology' },
]

function isNavActive(item, pathname) {
  if (item.end) return pathname === item.to
  return (
    pathname === item.to ||
    pathname.startsWith(`${item.to}/`) ||
    (item.match ?? []).some((prefix) => pathname.startsWith(prefix))
  )
}

/** Header call to action: points to the next useful page rather than the current one. */
function headerCta(pathname) {
  if (pathname.startsWith('/dashboard') || pathname.startsWith('/analysis/')) {
    return { to: '/planner', label: 'Cooling planner' }
  }
  return { to: '/dashboard', label: 'Open dashboard' }
}

/** Reads the tone of the section under the floating nav ([data-tone="night"]). */
function useToneUnderNav(pathname) {
  const [tone, setTone] = useState('light')
  useEffect(() => {
    let frame = 0
    const read = () => {
      frame = 0
      const probe = document.elementFromPoint(window.innerWidth / 2, 36)
      const night = probe?.closest?.('[data-tone="night"]')
      setTone(night ? 'night' : 'light')
    }
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(read)
    }
    read()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
    }
  }, [pathname])
  return tone
}

export default function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const [hidden, setHidden] = useState(false)
  const location = useLocation()
  const reduceMotion = useReducedMotion()
  const { scrollY } = useScroll()
  const tone = useToneUnderNav(location.pathname)
  const cta = headerCta(location.pathname)
  const night = tone === 'night' && !mobileOpen
  const menuButtonRef = useRef(null)

  useMotionValueEvent(scrollY, 'change', (latest) => {
    const previous = scrollY.getPrevious() ?? latest
    if (reduceMotion || latest < 80) return setHidden(false)
    if (latest - previous > 4) setHidden(true)
    else if (previous - latest > 4) setHidden(false)
  })

  useEffect(() => {
    setMobileOpen(false)
    window.scrollTo({ top: 0, behavior: 'auto' })
  }, [location.pathname])

  useEffect(() => {
    if (!mobileOpen) return undefined
    const onKey = (event) => {
      if (event.key === 'Escape') {
        setMobileOpen(false)
        menuButtonRef.current?.focus()
      }
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [mobileOpen])

  const concealed = hidden && !mobileOpen

  return (
    <div className="relative min-h-screen overflow-x-clip">
      <a
        href="#main"
        className="fixed left-3 top-3 z-[2000] -translate-y-[160%] rounded-full bg-ink px-4 py-2.5 text-sm text-paper transition focus-visible:translate-y-0"
      >
        Skip to content
      </a>

      <motion.header
        initial={false}
        animate={{ y: concealed ? -110 : 0 }}
        transition={reduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 360, damping: 36 }}
        className={cn(
          'fixed inset-x-0 top-3 z-[900] mx-auto w-[min(1180px,calc(100%-1.5rem))] sm:top-4',
          night && 'on-night',
        )}
      >
        <LiquidGlass
          tone={night ? 'night' : 'light'}
          radius={28}
          refraction={14}
          bezel={18}
          className="flex h-14 items-center justify-between gap-3 pl-4 pr-2"
        >
          <Brand tone={night ? 'night' : 'ink'} />

          <nav className="hidden items-center gap-1 lg:flex" aria-label="Primary">
            {NAV_ITEMS.map((item) => {
              const isActive = isNavActive(item, location.pathname)
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  aria-current={isActive ? 'page' : undefined}
                  className={cn(
                    'relative rounded-full px-3.5 py-2 text-[14px] font-medium transition-colors',
                    night
                      ? isActive
                        ? 'text-night-text'
                        : 'text-night-muted hover:text-night-text'
                      : isActive
                        ? 'text-ink'
                        : 'text-ink-3 hover:text-ink',
                  )}
                >
                  <>
                    {isActive && (
                      <motion.span
                        layoutId="nav-active"
                        aria-hidden="true"
                        className={cn(
                          'absolute inset-x-3 -bottom-[3px] h-[2px] rounded-full',
                          night ? 'bg-night-text' : 'bg-ink',
                        )}
                        transition={reduceMotion ? { duration: 0 } : { type: 'spring', stiffness: 420, damping: 36 }}
                      />
                    )}
                    <span className="relative">{item.label}</span>
                  </>
                </Link>
              )
            })}
          </nav>

          <div className="flex items-center gap-2">
            <GlassButton
              as={Link}
              to={cta.to}
              tone={night ? 'light' : 'ink'}
              size="sm"
              icon={ArrowRight}
              className="hidden sm:inline-flex"
            >
              {cta.label}
            </GlassButton>
            <button
              ref={menuButtonRef}
              type="button"
              className={cn(
                'grid h-11 w-11 place-items-center rounded-full lg:hidden',
                night ? 'text-night-text' : 'text-ink',
              )}
              aria-expanded={mobileOpen}
              aria-controls="mobile-navigation"
              aria-label={mobileOpen ? 'Close navigation' : 'Open navigation'}
              onClick={() => setMobileOpen((value) => !value)}
            >
              {mobileOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </LiquidGlass>

        <AnimatePresence>
          {mobileOpen && (
            <motion.div
              id="mobile-navigation"
              initial={reduceMotion ? false : { opacity: 0, y: -8, scale: 0.98 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={reduceMotion ? { opacity: 0 } : { opacity: 0, y: -8, scale: 0.98 }}
              transition={{ duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
              className="mt-2 origin-top lg:hidden"
            >
              <LiquidGlass radius={22} refraction={10} className="p-2">
                <nav aria-label="Mobile" className="flex flex-col">
                  {NAV_ITEMS.map((item) => {
                    const isActive = isNavActive(item, location.pathname)
                    return (
                      <Link
                        key={item.to}
                        to={item.to}
                        aria-current={isActive ? 'page' : undefined}
                        className={cn(
                          'flex min-h-[52px] items-center justify-between rounded-2xl px-4 text-[17px] font-medium transition',
                          isActive ? 'bg-ink text-paper' : 'text-ink hover:bg-plaster-2',
                        )}
                      >
                        {item.label}
                        <ArrowRight size={16} className="opacity-50" />
                      </Link>
                    )
                  })}
                </nav>
              </LiquidGlass>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.header>

      <main id="main" className="relative">
        <Suspense fallback={<RouteFallback />}>
          <Outlet />
        </Suspense>
      </main>

      <footer className="border-t border-line bg-plaster-2">
        <div className="mx-auto grid max-w-[1440px] gap-10 px-4 py-14 sm:px-6 md:grid-cols-[1.3fr_1fr_1fr] lg:px-10">
          <div className="max-w-sm">
            <div className="flex items-center gap-2.5">
              <BrandMark className="h-7 w-7" />
              <span className="font-display text-[15px] font-semibold text-ink" style={{ fontStretch: '112%' }}>
                Heatmap<span className="text-[#A8341A]"> AI</span>
              </span>
            </div>
            <p className="mt-4 text-sm leading-relaxed text-ink-3">
              Screens city zones for surface heat, sparse vegetation and dense built-up cover, explains each score and
              ranks candidate cooling actions.
            </p>
          </div>
          <div>
            <p className="text-sm font-semibold text-ink">Product</p>
            <ul className="mt-3 space-y-2 text-sm">
              {NAV_ITEMS.map((item) => (
                <li key={item.to}>
                  <Link to={item.to} className="text-ink-3 transition-colors hover:text-ink">
                    {item.label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
          {import.meta.env.DEV && (
            <div>
              <p className="text-sm font-semibold text-ink">Local services</p>
              <ul className="mt-3 space-y-2 text-sm text-ink-3">
                <li>
                  Web console <span className="num text-xs">:5173</span>
                </li>
                <li>
                  Analysis API <span className="num text-xs">:8000</span>
                </li>
                <li>
                  Geospatial API <span className="num text-xs">:8001</span>
                </li>
              </ul>
            </div>
          )}
        </div>
        <div className="border-t border-line">
          <p className="mx-auto max-w-[1440px] px-4 py-5 text-xs leading-relaxed text-ink-3 sm:px-6 lg:px-10">
            The demo dataset is synthetic and illustrative, not satellite-observed. Land-surface temperature is not air
            temperature. Scores come from a transparent rule-based heuristic, not a trained model. Results are not
            decision-grade.
          </p>
        </div>
      </footer>
    </div>
  )
}
