import { useEffect, useRef, useState } from 'react'
import { useReducedMotion } from 'framer-motion'
import { BrandMark } from '../common/Brand'
import { cn } from '../../utils/cn'

// The isotherm mark with its real colours, fed to the reveal as an SVG source.
const MARK_SVG =
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">' +
  '<path d="M16 3.5c7.6 0 12.5 4.6 12.5 11.6 0 8-5.7 13.4-12.9 13.4C8.4 28.5 3.5 23.6 3.5 16.6 3.5 8.7 8.8 3.5 16 3.5Z" fill="none" stroke="#11181B" stroke-width="1.6"/>' +
  '<path d="M16.4 8.6c4.4 0 7.4 2.9 7.4 7 0 4.6-3.3 7.8-7.6 7.8-4.2 0-7.1-2.9-7.1-7 0-4.6 3.1-7.8 7.3-7.8Z" fill="none" stroke="#11181B" stroke-width="1.6"/>' +
  '<circle cx="16.7" cy="15.9" r="3.1" fill="#C8401F"/></svg>'

const SESSION_KEY = 'heatmap-ai:brand-reveal:v1'
// Canvas side relative to the tile: room for the droplet shadow and the rim light.
const CANVAS_RATIO = 1.6

function alreadyPlayed() {
  try {
    return window.sessionStorage.getItem(SESSION_KEY) === '1'
  } catch {
    return false
  }
}

function markPlayed() {
  try {
    window.sessionStorage.setItem(SESSION_KEY, '1')
  } catch {
    /* storage unavailable: the reveal may play again, which is harmless */
  }
}

function supportsWebGL2() {
  try {
    const probe = document.createElement('canvas')
    const gl = probe.getContext('webgl2')
    gl?.getExtension('WEBGL_lose_context')?.loseContext()
    return Boolean(gl)
  } catch {
    return false
  }
}

/**
 * First-visit brand reveal: a droplet of glass condenses over the isotherm mark,
 * spreads into a tile and lets go, leaving the flat mark (about 1.8 s).
 * Plays once per browser session, never blocks input, and falls back to the
 * static mark for reduced motion, missing WebGL 2 or a lost context.
 * Engine: zanwei/glass-icon-reveal (MIT), see glassRevealEngine.js.
 */
export default function GlassReveal({ size = 84, background = '#E8EBE9', className }) {
  const reduceMotion = useReducedMotion()
  const canvasRef = useRef(null)
  const [mode, setMode] = useState(() => {
    if (typeof window === 'undefined') return 'static'
    return alreadyPlayed() ? 'static' : 'pending'
  })

  useEffect(() => {
    if (mode !== 'pending') return undefined
    if (reduceMotion || !supportsWebGL2()) {
      setMode('static')
      return undefined
    }
    markPlayed()

    let cancelled = false
    let frame = 0
    let renderer = null
    const canvas = canvasRef.current
    const finish = () => {
      if (cancelled) return
      cancelled = true
      cancelAnimationFrame(frame)
      renderer?.dispose()
      renderer = null
      setMode('static')
    }
    const onLost = (event) => {
      event.preventDefault()
      finish()
    }
    canvas.addEventListener('webglcontextlost', onLost)

    import('./glassRevealEngine')
      .then(async ({ BASE, createRenderer, endOf, frameAt, makeLogoFromSvg }) => {
        if (cancelled) return
        const logo = await makeLogoFromSvg(MARK_SVG)
        if (cancelled) return
        renderer = createRenderer(canvas)
        if (!renderer) return finish()
        renderer.setLogo(logo)
        // Upstream light look, shortened hold, tuned to the plaster surface.
        const P = {
          ...BASE,
          originalColors: true,
          background,
          logoScale: 0.66,
          finalScale: 0.86,
          present: 0.75,
          startZoom: 2.2,
          dispersion: 1.2,
          glow: 0.9,
          ripple: 0.6,
          shadow: 0.8,
        }
        const end = endOf(P)
        const dpr = Math.min(window.devicePixelRatio || 1, 2)
        const side = Math.round(size * CANVAS_RATIO * dpr)
        canvas.width = side
        canvas.height = side
        setMode('playing')
        let start = 0
        const tick = (now) => {
          if (cancelled) return
          if (!start) start = now
          const t = Math.min(end, (now - start) / 1000)
          renderer.render(frameAt(t, P), side, side, size * dpr)
          if (t >= end) finish()
          else frame = requestAnimationFrame(tick)
        }
        frame = requestAnimationFrame(tick)
      })
      .catch(finish)

    return () => {
      canvas.removeEventListener('webglcontextlost', onLost)
      if (!cancelled) {
        cancelled = true
        cancelAnimationFrame(frame)
        renderer?.dispose()
      }
    }
    // The reveal is decided once per mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const markSize = Math.round(size * 0.86 * 0.75)
  return (
    <span
      className={cn('relative inline-grid shrink-0 place-items-center', className)}
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      {mode !== 'static' && (
        <canvas
          ref={canvasRef}
          className={cn(
            'pointer-events-none absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2',
            mode === 'playing' ? 'visible' : 'invisible',
          )}
          style={{ width: size * CANVAS_RATIO, height: size * CANVAS_RATIO }}
        />
      )}
      {mode === 'static' && <BrandMark style={{ width: markSize, height: markSize }} />}
    </span>
  )
}
