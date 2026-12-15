// DEV ONLY — Liquid Glass comparison lab. Routed only when import.meta.env.DEV.
// A = current production LiquidGlass/GlassButton, B = 21st designali (unavailable:
// free retrieval quota exhausted 2026-12-15, see docs/COMPONENT_PROVENANCE.md),
// C = prototype improved optical glass (LabGlass below), D = frosted fallback.
import { useEffect, useId, useRef, useState } from 'react'
import LiquidGlass, { GLASS } from '../components/ui/LiquidGlass'
import GlassButton from '../components/ui/GlassButton'
import HeroCity from '../components/landing/HeroCity'

/* ---------- prototype C: LabGlass (to be ported into LiquidGlass.jsx on win) ---------- */
const sat = (v) => Math.min(1, Math.max(0, v))

function canRefract() {
  if (typeof navigator === 'undefined') return false
  const ua = navigator.userAgent || ''
  const brands = navigator.userAgentData?.brands?.map((b) => b.brand).join(' ') || ''
  return /Chrome|Chromium|Edg/.test(ua) && !/Firefox|FxiOS/.test(ua) && /Chrom|Edg|Google/.test(brands + ua)
}

function sdfRR(px, py, hw, hh, r, x, y) {
  const qx = Math.abs(x) - (hw - r)
  const qy = Math.abs(y) - (hh - r)
  const ax = Math.max(qx, 0), ay = Math.max(qy, 0)
  return Math.hypot(ax, ay) + Math.min(Math.max(qx, qy), 0) - r
}

const fieldCache = new Map()
function buildFieldFixed(w, h, radius, bezel) {
  const key = `${w}x${h}:${radius}:${bezel}`
  if (fieldCache.has(key)) return fieldCache.get(key)
  const k = Math.min(1, 320 / Math.max(w, h))
  const fw = Math.max(2, Math.round(w * k)), fh = Math.max(2, Math.round(h * k))
  const cv = document.createElement('canvas'); cv.width = fw; cv.height = fh
  const ctx = cv.getContext('2d')
  const img = ctx.createImageData(fw, fh)
  const hw = fw / 2, hh = fh / 2, r = Math.min(radius * k, hw, hh), bz = Math.max(1, bezel * k)
  const eps = 1.5
  for (let y = 0; y < fh; y++) for (let x = 0; x < fw; x++) {
    const px = x + 0.5 - hw, py = y + 0.5 - hh
    const d = sdfRR(px, py, hw, hh, r, px, py)
    const i = (y * fw + x) * 4
    if (d > 0) { img.data[i] = 128; img.data[i + 1] = 128; img.data[i + 2] = 128; img.data[i + 3] = 0; continue }
    const gx = sdfRR(px, py, hw, hh, r, px + eps, py) - sdfRR(px, py, hw, hh, r, px - eps, py)
    const gy = sdfRR(px, py, hw, hh, r, px, py + eps) - sdfRR(px, py, hw, hh, r, px, py - eps)
    const gl = Math.hypot(gx, gy) || 1
    const t = sat(-d / bz)                 // 0 at rim -> 1 deep inside
    const edge = Math.pow(1 - t, 1.6)      // peak at rim, 0 deep inside AND outside
    img.data[i] = 255 * (0.5 - 0.5 * (gx / gl) * edge)
    img.data[i + 1] = 255 * (0.5 - 0.5 * (gy / gl) * edge)
    img.data[i + 2] = 128; img.data[i + 3] = 255
  }
  ctx.putImageData(img, 0, 0)
  const url = cv.toDataURL('image/png')
  if (fieldCache.size > 40) fieldCache.clear()
  fieldCache.set(key, url)
  return url
}

let hostSvg = null
function filterHost() {
  if (hostSvg && document.body.contains(hostSvg)) return hostSvg
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg')
  svg.setAttribute('width', '0'); svg.setAttribute('height', '0')
  svg.setAttribute('style', 'position:fixed;width:0;height:0;pointer-events:none')
  svg.setAttribute('aria-hidden', 'true')
  document.body.appendChild(svg); hostSvg = svg
  return svg
}

const LAB_TONES = {
  light: { text: '#11181b', tintOn: 'rgba(246,247,246,0.50)', tintOff: 'rgba(246,247,246,0.86)' },
  ink: { text: '#f6f7f6', tintOn: 'rgba(17,24,27,0.68)', tintOff: 'rgba(17,24,27,0.94)' },
  night: { text: '#e6ecea', tintOn: 'rgba(21,29,33,0.45)', tintOff: 'rgba(21,29,33,0.90)' },
}

function LabGlass({ as = 'div', tone = 'light', radius = 999, refraction = 14, bezel = 20, blur = 1.2, className = '', style, children, ...rest }) {
  const ref = useRef(null)
  const uid = useId().replace(/[^a-zA-Z0-9]/g, '')
  const fid = `lab-${uid}`
  const [on, setOn] = useState(false)
  const [mediaReduce, setMediaReduce] = useState(false)
  const [mode, setMode] = useState(() => document.documentElement.dataset.glass || 'system')

  useEffect(() => {
    const mq = window.matchMedia('(prefers-reduced-transparency: reduce)')
    const sync = () => setMediaReduce(mq.matches)
    sync(); mq.addEventListener?.('change', sync)
    const mo = new MutationObserver(() => setMode(document.documentElement.dataset.glass || 'system'))
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ['data-glass'] })
    return () => { mq.removeEventListener?.('change', sync); mo.disconnect() }
  }, [])

  const allowed = mode === 'enhanced' ? true : mode === 'reduced' ? false : !mediaReduce

  useEffect(() => {
    const el = ref.current
    if (!el || !canRefract() || refraction <= 0 || !allowed) { setOn(false); return }
    let raf = 0, filterEl = null
    const apply = () => {
      cancelAnimationFrame(raf)
      raf = requestAnimationFrame(() => {
        const w = Math.round(el.getBoundingClientRect().width), h = Math.round(el.getBoundingClientRect().height)
        if (!w || !h) return
        const host = filterHost()
        if (filterEl) filterEl.remove()
        filterEl = document.createElementNS('http://www.w3.org/2000/svg', 'filter')
        filterEl.setAttribute('id', fid)
        filterEl.setAttribute('x', '0'); filterEl.setAttribute('y', '0')
        filterEl.setAttribute('width', String(w)); filterEl.setAttribute('height', String(h))
        filterEl.setAttribute('filterUnits', 'userSpaceOnUse')
        filterEl.innerHTML = `<feImage href="${buildFieldFixed(w, h, radius, bezel)}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="field"/><feDisplacementMap in="SourceGraphic" in2="field" scale="${refraction * 2}" xChannelSelector="R" yChannelSelector="G"/>`
        host.appendChild(filterEl)
        setOn(true)
      })
    }
    apply()
    const ro = new ResizeObserver(apply); ro.observe(el)
    return () => { cancelAnimationFrame(raf); ro.disconnect(); filterEl?.remove(); setOn(false) }
  }, [allowed, refraction, bezel, radius, fid])

  const t = LAB_TONES[tone] || LAB_TONES.light
  const Tag = as
  return (
    <Tag ref={ref} {...rest} className={`relative isolate ${className}`} style={{ borderRadius: radius, color: t.text, ...style }}>
      <span aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10" style={{
        borderRadius: radius,
        backdropFilter: on ? `url(#${fid}) blur(${blur}px) saturate(1.35) brightness(1.05)` : 'blur(var(--glass-blur-fallback)) saturate(1.4)',
        WebkitBackdropFilter: on ? undefined : 'blur(var(--glass-blur-fallback)) saturate(1.4)',
      }} />
      <span aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10" style={{ borderRadius: radius, background: on ? t.tintOn : t.tintOff }} />
      <span aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10" style={{
        borderRadius: radius, opacity: on ? 1 : 0.35,
        background: 'linear-gradient(180deg, rgba(255,255,255,0.34) 0%, rgba(255,255,255,0.05) 38%, rgba(255,255,255,0) 55%), linear-gradient(0deg, rgba(255,255,255,0.14) 0%, rgba(255,255,255,0) 34%)',
      }} />
      <span aria-hidden="true" className="pointer-events-none absolute inset-0 -z-10" style={{
        borderRadius: radius,
        boxShadow: 'inset 0 1px 0 rgba(255,255,255,0.65), inset 0 -1px 1px rgba(255,255,255,0.25), inset 1px 0 1px rgba(255,255,255,0.20), inset -1px 0 1px rgba(255,255,255,0.20), inset 0 0 0 1px rgba(255,255,255,0.22), 0 12px 32px rgba(17,24,27,0.18)',
      }} />
      {children}
    </Tag>
  )
}

/* ---------- test backgrounds (lab only) ---------- */
function PatternBg() {
  return (
    <svg className="absolute inset-0 h-full w-full" preserveAspectRatio="xMidYMid slice" viewBox="0 0 1200 480" aria-hidden="true">
      <rect width="1200" height="480" fill="#f6f7f6" />
      {Array.from({ length: 39 }, (_, i) => <line key={`v${i}`} x1={i * 32} y1="0" x2={i * 32} y2="480" stroke="#11181b" strokeWidth="2" />)}
      {Array.from({ length: 16 }, (_, i) => <line key={`h${i}`} x1="0" y1={i * 32} x2="1200" y2={i * 32} stroke="#11181b" strokeWidth="2" />)}
      <line x1="0" y1="480" x2="1200" y2="0" stroke="#c8401f" strokeWidth="10" />
      <circle cx="960" cy="130" r="86" fill="none" stroke="#11181b" strokeWidth="14" />
      <circle cx="240" cy="350" r="60" fill="#0f6e62" />
      <text x="48" y="96" fontFamily="monospace" fontSize="44" fontWeight="700" fill="#11181b">QUAY STREET 42.6°C</text>
      <text x="640" y="420" fontFamily="monospace" fontSize="36" fontWeight="700" fill="#11181b">BLOCK 7 · LST</text>
    </svg>
  )
}

function MapBg() {
  return (
    <svg className="absolute inset-0 h-full w-full" preserveAspectRatio="xMidYMid slice" viewBox="0 0 1200 480" aria-hidden="true">
      <rect width="1200" height="480" fill="#dde3da" />
      <rect x="60" y="40" width="330" height="180" fill="#c9d4c5" />
      <rect x="800" y="260" width="340" height="180" fill="#c9d4c5" />
      <rect x="460" y="60" width="220" height="120" fill="#f2ead8" />
      <path d="M0 250 H1200 M300 0 V480 M760 0 V480 M0 120 H1200" stroke="#ffffff" strokeWidth="26" />
      <path d="M0 250 H1200 M300 0 V480 M760 0 V480 M0 120 H1200" stroke="#9aa79b" strokeWidth="2" fill="none" />
      <path d="M90 410 C 300 300, 420 340, 560 250 S 900 140, 1110 90" fill="none" stroke="#c8401f" strokeWidth="9" />
      <circle cx="90" cy="410" r="16" fill="#11181b" /><circle cx="1110" cy="90" r="16" fill="#c8401f" />
      <text x="80" y="110" fontFamily="sans-serif" fontSize="30" fontWeight="600" fill="#3c4a3f">RIVERSIDE AVE</text>
      <text x="820" y="330" fontFamily="sans-serif" fontSize="30" fontWeight="600" fill="#3c4a3f">CENTRAL PARK</text>
      <text x="470" y="470" fontFamily="sans-serif" fontSize="26" fill="#3c4a3f">OLD TOWN N</text>
    </svg>
  )
}

function Specimens({ id }) {
  return (
    <div className="relative z-10 flex flex-wrap items-start gap-x-10 gap-y-6 px-6 py-8">
      <figure className="m-0">
        <figcaption className="mb-2 inline-block rounded bg-white/80 px-2 py-1 font-mono text-xs font-bold tracking-widest text-black/80">A · CURRENT</figcaption>
        <div className="flex flex-wrap items-center gap-3">
          <GlassButton tone="ink" size="lg">Run the demo analysis</GlassButton>
          <GlassButton tone="light" size="lg">How the score works</GlassButton>
        </div>
        <LiquidGlass {...GLASS.nav} tone="light" className="mt-3 inline-flex h-11 items-center gap-2 px-4 text-sm font-semibold">
          <span className="inline-block h-2 w-2 rounded-full bg-[#0f6e62]" /> Overview <span className="text-black/50">Map</span>
        </LiquidGlass>
      </figure>
      <figure className="m-0">
        <figcaption className="mb-2 inline-block rounded bg-white/80 px-2 py-1 font-mono text-xs font-bold tracking-widest text-black/80">C · IMPROVED OPTICAL</figcaption>
        <div className="flex flex-wrap items-center gap-3">
          <LabGlass as="button" tone="ink" className="inline-flex h-[52px] items-center px-6 text-[15px] font-semibold" data-lab={`${id}-c-ink`}>Run the demo analysis</LabGlass>
          <LabGlass as="button" tone="light" className="inline-flex h-[52px] items-center px-6 text-[15px] font-semibold" data-lab={`${id}-c-light`}>How the score works</LabGlass>
        </div>
        <LabGlass tone="light" refraction={16} bezel={22} className="mt-3 inline-flex h-11 items-center gap-2 px-4 text-sm font-semibold" data-lab={`${id}-c-nav`}>
          <span className="inline-block h-2 w-2 rounded-full bg-[#0f6e62]" /> Overview <span className="text-black/50">Map</span>
        </LabGlass>
      </figure>
      <figure className="m-0">
        <figcaption className="mb-2 inline-block rounded bg-white/80 px-2 py-1 font-mono text-xs font-bold tracking-widest text-black/80">D · FROSTED FALLBACK</figcaption>
        <div className="flex flex-wrap items-center gap-3">
          <LiquidGlass refraction={0} tone="ink" className="inline-flex h-[52px] items-center px-6 text-[15px] font-semibold text-[#f6f7f6]">Run the demo analysis</LiquidGlass>
          <LiquidGlass refraction={0} tone="light" className="inline-flex h-[52px] items-center px-6 text-[15px] font-semibold text-[#11181b]">How the score works</LiquidGlass>
        </div>
        <LiquidGlass refraction={0} tone="light" className="mt-3 inline-flex h-11 items-center gap-2 px-4 text-sm font-semibold text-[#11181b]">
          <span className="inline-block h-2 w-2 rounded-full bg-[#0f6e62]" /> Overview <span className="text-black/50">Map</span>
        </LiquidGlass>
      </figure>
    </div>
  )
}

export default function GlassLabPage() {
  const [mode, setMode] = useState('system')
  const applyMode = (m) => {
    setMode(m)
    if (m === 'system') delete document.documentElement.dataset.glass
    else document.documentElement.dataset.glass = m
  }
  useEffect(() => () => { delete document.documentElement.dataset.glass }, [])
  return (
    <div className="pb-16">
      <header className="mx-auto max-w-6xl px-6 pt-28">
        <p className="font-mono text-xs font-bold tracking-[0.2em] text-[#0f6e62]">DEV ONLY · DO NOT SHIP</p>
        <h1 className="display-lg mt-2">Liquid Glass material lab</h1>
        <p className="mt-3 max-w-2xl text-[15px] leading-relaxed text-[#11181b]/70">
          A current production glass · B 21st designali (quota exhausted, unavailable) · C improved optical prototype ·
          D frosted fallback. Mode controls the prototype mechanism only; production respects the OS preference.
        </p>
        <div className="mt-4 flex gap-2" role="group" aria-label="Lab glass mode">
          {['system', 'enhanced', 'reduced'].map((m) => (
            <button key={m} type="button" onClick={() => applyMode(m)} aria-pressed={mode === m}
              className={`rounded-full px-4 py-2 text-sm font-semibold ${mode === m ? 'bg-[#11181b] text-white' : 'bg-white text-[#11181b] shadow'}`}>
              {m[0].toUpperCase() + m.slice(1)}
            </button>
          ))}
        </div>
      </header>

      <section className="relative mt-10 overflow-hidden" aria-label="High contrast pattern">
        <PatternBg />
        <Specimens id="pattern" />
      </section>

      <section className="relative mt-2 overflow-hidden" aria-label="Map like background">
        <MapBg />
        <Specimens id="map" />
        <div className="relative z-10 px-6 pb-8">
          <LabGlass tone="light" radius={20} refraction={12} bezel={18} className="w-[300px] p-4" data-lab="map-c-panel">
            <p className="text-sm font-bold">Zone 7 · Riverside</p>
            <p className="mt-1 text-[13px] leading-snug opacity-70">Surface temp 42.6°C · tree canopy 18% · runoff risk moderate. Text over refracted map roads must stay readable.</p>
          </LabGlass>
        </div>
      </section>

      <section className="relative mt-2 h-[380px] overflow-hidden bg-[#0e1417]" aria-label="Three.js city">
        <HeroCity progress={0.35} className="absolute inset-0" />
        <Specimens id="city" />
      </section>

      <section className="relative mt-2 overflow-hidden bg-[#e8ebe9]" aria-label="Solid plaster">
        <Specimens id="solid" />
      </section>
    </div>
  )
}
