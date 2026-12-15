import { forwardRef, useEffect, useId, useRef, useState } from 'react'
import { cn } from '../../utils/cn'

/**
 * Liquid Glass surface.
 *
 * Adapted from "Apple Tahoe Liquid Glass Button" by jahed / Moderato on
 * 21st.dev (https://21st.dev/@jahed/components/apple-tahoe-liquid-glass-button).
 * Kept: the rim displacement field (circular falloff toward the edge, outward
 * normal packed into R/G) fed to an SVG feDisplacementMap through
 * backdrop-filter, Chromium-only refraction with a frosted fallback elsewhere.
 * Changed: squircle tessellation replaced by an analytic rounded-rect SDF,
 * springs, dispersion, overlay canvas and cva removed, rim light moved to a
 * CSS inset-shadow stack, tones mapped to the Survey Plate tokens.
 * Refinement (material lab, docs/qa/screenshots/glass-lab-*.png): displacement
 * peaks at the rim and is neutral outside the shape, the refracting state uses
 * clearer *-tint-on tokens so the bend stays visible, and separate specular /
 * rim layers carry the material where the background has nothing to refract.
 * Respects prefers-reduced-transparency live; html[data-glass="enhanced"|"reduced"]
 * is an explicit user override of the system preference.
 *
 * Use only for floating layers: navigation, map controls, inspectors.
 */

let engine = null
function canRefract() {
  if (engine !== null) return engine
  if (typeof navigator === 'undefined' || typeof document === 'undefined') return (engine = false)
  const ua = navigator.userAgent
  const brands = navigator.userAgentData?.brands
  const chromium = brands?.length
    ? brands.some((b) => /Chromium|Google Chrome|Microsoft Edge/i.test(b.brand))
    : /(Chrome|Chromium|Edg)\/\d+/.test(ua) && !/Firefox\//.test(ua)
  return (engine = Boolean(chromium))
}

const fieldCache = new Map()

function sat(v) {
  return v < 0 ? 0 : v > 1 ? 1 : v
}

/** Displacement field for a rounded rectangle, encoded as a PNG data URL. */
function buildField(w, h, radius, bezel) {
  const key = `${w}x${h}r${radius}b${bezel}`
  if (fieldCache.has(key)) return fieldCache.get(key)

  const k = Math.min(1, 320 / Math.max(w, h))
  const mw = Math.max(2, Math.round(w * k))
  const mh = Math.max(2, Math.round(h * k))
  const canvas = document.createElement('canvas')
  canvas.width = mw
  canvas.height = mh
  const ctx = canvas.getContext('2d')
  if (!ctx) return ''
  const img = ctx.createImageData(mw, mh)
  const data = img.data
  const hw = w / 2
  const hh = h / 2
  const r = Math.min(radius, hw, hh)
  const bz = Math.max(1, Math.min(bezel, hw, hh))

  for (let j = 0; j < mh; j += 1) {
    const py = (j + 0.5) / k - hh
    for (let i = 0; i < mw; i += 1) {
      const px = (i + 0.5) / k - hw
      const qx = Math.abs(px) - (hw - r)
      const qy = Math.abs(py) - (hh - r)
      const ox = Math.max(qx, 0)
      const oy = Math.max(qy, 0)
      const d = Math.hypot(ox, oy) + Math.min(Math.max(qx, qy), 0) - r
      let nx
      let ny
      if (qx > 0 && qy > 0) {
        const len = Math.hypot(qx, qy) || 1
        nx = (qx / len) * Math.sign(px)
        ny = (qy / len) * Math.sign(py)
      } else if (qx > qy) {
        nx = Math.sign(px)
        ny = 0
      } else {
        nx = 0
        ny = Math.sign(py)
      }
      const o = (j * mw + i) * 4
      if (d > 0) {
        // Outside the shape: neutral field, no displacement bleed.
        data[o] = 128
        data[o + 1] = 128
        data[o + 2] = 128
        data[o + 3] = 0
        continue
      }
      const depth = sat(-d / bz) // 0 at rim -> 1 deep inside
      const edge = Math.pow(1 - depth, 1.6)
      data[o] = Math.round(255 * (0.5 - nx * edge * 0.5))
      data[o + 1] = Math.round(255 * (0.5 - ny * edge * 0.5))
      data[o + 2] = 128
      data[o + 3] = 255
    }
  }
  ctx.putImageData(img, 0, 0)
  const url = canvas.toDataURL('image/png')
  if (fieldCache.size > 40) fieldCache.delete(fieldCache.keys().next().value)
  fieldCache.set(key, url)
  return url
}

let defs = null
function filterHost() {
  if (defs) return defs
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  svg.setAttribute('aria-hidden', 'true')
  svg.setAttribute('width', '0')
  svg.setAttribute('height', '0')
  svg.style.cssText = 'position:fixed;width:0;height:0;overflow:hidden;pointer-events:none'
  document.body.appendChild(svg)
  defs = svg
  return svg
}

// Tones read the material tokens in index.css (--glass-*).
const TONES = {
  light: { tint: 'var(--glass-light-tint)', tintOn: 'var(--glass-light-tint-on)', fallbackTint: 'var(--glass-light-fallback)', rim: 'var(--glass-light-rim)' },
  ink: { tint: 'var(--glass-ink-tint)', tintOn: 'var(--glass-ink-tint-on)', fallbackTint: 'var(--glass-ink-fallback)', rim: 'var(--glass-ink-rim)' },
  night: { tint: 'var(--glass-night-tint)', tintOn: 'var(--glass-night-tint-on)', fallbackTint: 'var(--glass-night-fallback)', rim: 'var(--glass-night-rim)' },
}

/** Shape presets: refraction strength and bevel by role. */
export const GLASS = {
  nav: { radius: 999, refraction: 18, bezel: 22 },
  control: { radius: 999, refraction: 16, bezel: 20 },
  button: { radius: 999, refraction: 18, bezel: 22 },
  panel: { radius: 18, refraction: 14, bezel: 20 },
}

const LiquidGlass = forwardRef(function LiquidGlass(
  {
    as: Tag = 'div',
    radius = 999,
    refraction = 12,
    bezel = 14,
    blur = 0.8,
    tone = 'light',
    className,
    style,
    children,
    ...rest
  },
  forwardedRef,
) {
  const localRef = useRef(null)
  const id = useId().replace(/:/g, '')
  const filterId = `lg-${id}`
  const [refracting, setRefracting] = useState(false)
  const [mediaReduce, setMediaReduce] = useState(false)
  const [glassMode, setGlassMode] = useState(() => document.documentElement?.dataset.glass || 'system')
  const palette = TONES[tone] ?? TONES.light

  // Live preference: OS reduced-transparency, overridable by html[data-glass].
  useEffect(() => {
    const mq = window.matchMedia?.('(prefers-reduced-transparency: reduce)')
    if (!mq) return undefined
    const sync = () => setMediaReduce(mq.matches)
    sync()
    mq.addEventListener?.('change', sync)
    const mo = new MutationObserver(() => setGlassMode(document.documentElement.dataset.glass || 'system'))
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-glass'] })
    return () => {
      mq.removeEventListener?.('change', sync)
      mo.disconnect()
    }
  }, [])

  const transparencyAllowed = glassMode === 'enhanced' ? true : glassMode === 'reduced' ? false : !mediaReduce

  useEffect(() => {
    const node = localRef.current
    if (!node || !canRefract() || refraction <= 0 || !transparencyAllowed) {
      setRefracting(false)
      return undefined
    }

    let filter = null
    let frame = 0
    const measure = () => {
      frame = 0
      const rect = node.getBoundingClientRect()
      const w = Math.round(rect.width)
      const h = Math.round(rect.height)
      if (w < 4 || h < 4) return
      const r = Math.min(radius, w / 2, h / 2)
      const field = buildField(w, h, r, bezel)
      if (!field) return
      if (!filter) {
        filter = document.createElementNS('http://www.w3.org/2000/svg', 'filter')
        filter.setAttribute('id', filterId)
        filter.setAttribute('color-interpolation-filters', 'sRGB')
        filterHost().appendChild(filter)
      }
      filter.setAttribute('x', '0')
      filter.setAttribute('y', '0')
      filter.setAttribute('width', String(w))
      filter.setAttribute('height', String(h))
      filter.setAttribute('filterUnits', 'userSpaceOnUse')
      filter.innerHTML = `<feImage href="${field}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="field"/><feDisplacementMap in="SourceGraphic" in2="field" scale="${refraction * 2}" xChannelSelector="R" yChannelSelector="G"/>`
      setRefracting(true)
    }
    const observer = new ResizeObserver(() => {
      if (!frame) frame = requestAnimationFrame(measure)
    })
    observer.observe(node)
    measure()
    return () => {
      observer.disconnect()
      cancelAnimationFrame(frame)
      filter?.remove()
    }
  }, [filterId, radius, bezel, refraction, transparencyAllowed])

  const backdrop = refracting
    ? `url(#${filterId}) blur(${blur}px) saturate(var(--glass-saturate)) brightness(1.04)`
    : 'blur(var(--glass-blur-fallback)) saturate(1.4)'

  return (
    <Tag
      ref={(node) => {
        localRef.current = node
        if (typeof forwardedRef === 'function') forwardedRef(node)
        else if (forwardedRef) forwardedRef.current = node
      }}
      className={cn('relative isolate', className)}
      style={{ borderRadius: radius, ...style }}
      {...rest}
    >
      <span
        aria-hidden="true"
        className="glass-backdrop pointer-events-none absolute inset-0 -z-10"
        style={{
          borderRadius: 'inherit',
          backdropFilter: backdrop,
          // Chromium aliases the prefixed property; setting it would override the refraction.
          WebkitBackdropFilter: refracting ? undefined : 'blur(var(--glass-blur-fallback)) saturate(1.4)',
        }}
      />
      <span
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10 supports-[backdrop-filter]:hidden"
        style={{ borderRadius: 'inherit', background: palette.fallbackTint }}
      />
      <span
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10"
        style={{ borderRadius: 'inherit', background: refracting ? palette.tintOn : palette.tint }}
      />
      {/* Directional specular: top sheen + faint bottom bounce. Physical light, not decoration. */}
      <span
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10"
        style={{
          borderRadius: 'inherit',
          opacity: refracting ? 1 : 0.35,
          background:
            'linear-gradient(180deg, rgba(255,255,255,0.22) 0%, rgba(255,255,255,0.04) 20%, rgba(255,255,255,0) 38%), linear-gradient(0deg, rgba(255,255,255,0.10) 0%, rgba(255,255,255,0) 18%)',
        }}
      />
      <span
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 -z-10"
        style={{ borderRadius: 'inherit', boxShadow: palette.rim }}
      />
      {children}
    </Tag>
  )
})

export default LiquidGlass
