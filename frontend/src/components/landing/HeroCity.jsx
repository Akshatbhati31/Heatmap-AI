import { useEffect, useRef, useState } from 'react'
import { useReducedMotion } from 'framer-motion'
import { Loader2 } from 'lucide-react'
import Segmented from '../ui/Segmented'

const STAGES = [
  { value: '0', label: 'Surface', caption: 'The city as built: mass, streets, canopy.' },
  { value: '1', label: 'Thermal', caption: 'Surface heat gathers on dense fabric and pavement.' },
  { value: '2', label: 'Signals', caption: 'Sparse canopy and high built-up cover coincide.' },
  { value: '3', label: 'Cooling', caption: 'Canopy and cool surfaces are introduced.' },
]

function IsoBlock({ x, y, w, h, top, left, right }) {
  const base = [
    [x - w, y],
    [x, y + w / 2],
    [x + w, y],
    [x, y - w / 2],
  ]
  const topFace = base.map(([bx, by]) => `${bx},${by - h}`).join(' ')
  const leftFace = `${base[0][0]},${base[0][1] - h} ${base[1][0]},${base[1][1] - h} ${base[1][0]},${base[1][1]} ${base[0][0]},${base[0][1]}`
  const rightFace = `${base[1][0]},${base[1][1] - h} ${base[2][0]},${base[2][1] - h} ${base[2][0]},${base[2][1]} ${base[1][0]},${base[1][1]}`
  return (
    <g>
      <polygon points={leftFace} fill={left} />
      <polygon points={rightFace} fill={right} />
      <polygon points={topFace} fill={top} />
    </g>
  )
}

function StaticCity() {
  return (
    <svg
      viewBox="0 0 400 300"
      aria-hidden="true"
      className="absolute inset-0 h-full w-full"
      preserveAspectRatio="xMidYMid meet"
    >
      <defs>
        <radialGradient id="iso-heat" cx="50%" cy="60%" r="55%">
          <stop offset="0%" stopColor="#ff693d" stopOpacity="0.4" />
          <stop offset="60%" stopColor="#e5462b" stopOpacity="0.12" />
          <stop offset="100%" stopColor="#36c8ae" stopOpacity="0" />
        </radialGradient>
      </defs>
      <polygon points="200,258 46,180 200,102 354,180" fill="#0f1216" stroke="#232a32" strokeWidth="1" />
      <polygon points="200,258 46,180 200,102 354,180" fill="url(#iso-heat)" />
      <IsoBlock x={120} y={196} w={26} h={34} top="#8b929a" left="#3c434b" right="#565e67" />
      <IsoBlock x={168} y={182} w={22} h={62} top="#a3a9b0" left="#454c54" right="#626a73" />
      <IsoBlock x={212} y={198} w={28} h={44} top="#ffb59b" left="#7a3a26" right="#a3482c" />
      <IsoBlock x={260} y={186} w={24} h={70} top="#9aa1a8" left="#3e454d" right="#5a626b" />
      <IsoBlock x={300} y={200} w={20} h={30} top="#8fe3d3" left="#1f4b44" right="#2a6c60" />
      <g fill="#57a06a">
        <circle cx="86" cy="190" r="9" />
        <circle cx="100" cy="198" r="7" />
        <circle cx="74" cy="200" r="6" />
      </g>
      <g fill="#57a06a" opacity="0.8">
        <circle cx="322" cy="172" r="7" />
        <circle cx="334" cy="180" r="5" />
      </g>
    </svg>
  )
}

export default function HeroCity({ progress = 0, pinned = false }) {
  const frameRef = useRef(null)
  const canvasRef = useRef(null)
  const sceneRef = useRef(null)
  const progressRef = useRef(progress)
  const [manual, setManual] = useState(0)
  const [ready, setReady] = useState(false)
  const [failed, setFailed] = useState(false)
  const reduceMotion = useReducedMotion()

  const active = pinned ? progress : manual
  progressRef.current = active

  useEffect(() => {
    let cancelled = false
    let instance

    import('./heroCityScene')
      .then(({ createHeroCity }) => {
        if (cancelled || !canvasRef.current || !frameRef.current) return
        instance = createHeroCity({
          canvas: canvasRef.current,
          container: frameRef.current,
          reducedMotion: Boolean(reduceMotion),
        })
        sceneRef.current = instance
        instance.setProgress(progressRef.current)
        setReady(true)
      })
      .catch(() => {
        if (!cancelled) setFailed(true)
      })

    return () => {
      cancelled = true
      instance?.dispose()
      sceneRef.current = null
    }
  }, [reduceMotion])

  useEffect(() => {
    sceneRef.current?.setProgress(active)
  }, [active])

  const stageIndex = Math.min(3, Math.max(0, Math.round(active * 3)))
  const stage = STAGES[stageIndex]

  return (
    <div className="relative">
      <div
        ref={frameRef}
        className="hero-scene relative aspect-[4/3.5] sm:aspect-[4/3.1] lg:aspect-[4/3.7]"
      >
        <canvas ref={canvasRef} className="absolute inset-0 h-full w-full" aria-hidden="true" />

        {failed && <StaticCity />}

        {!ready && !failed && (
          <div className="absolute inset-0 grid place-items-center">
            <span className="inline-flex items-center gap-2 rounded-lg border border-white/10 bg-ink-950/60 px-3 py-2 font-mono text-[9px] uppercase tracking-[0.16em] text-slate-500">
              <Loader2 size={12} className="animate-spin" />
              Compiling urban model
            </span>
          </div>
        )}

        <div className="pointer-events-none absolute inset-x-4 top-4 z-10 flex items-start justify-between gap-3 sm:inset-x-5 sm:top-5">
          <span className="inline-flex items-center gap-2 font-mono text-[9px] uppercase tracking-[0.16em] text-slate-400">
            <span className="h-1.5 w-1.5 rounded-full bg-frost-500" aria-hidden="true" />
            Illustrative urban model
          </span>
          <span className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-600">
            ISO 31° / SYNTHETIC GRID
          </span>
        </div>

        <div className="pointer-events-none absolute inset-x-4 bottom-16 z-10 sm:inset-x-5 sm:bottom-20">
          <p className="font-mono text-[9px] uppercase tracking-[0.18em] text-thermal-300">
            Stage 0{stageIndex + 1} · {stage.label}
          </p>
          <p className="mt-1.5 max-w-[30ch] font-display text-sm leading-snug text-slate-100 sm:max-w-[34ch] sm:text-[15px]">
            {stage.caption}
          </p>
        </div>

        <div className="absolute inset-x-4 bottom-4 z-10 flex flex-col gap-2 sm:inset-x-5">
          {pinned ? (
            <ol className="flex items-center gap-1.5" aria-label="Model stages">
              {STAGES.map((item, index) => (
                <li key={item.value} className="flex-1">
                  <span
                    className={`block h-px w-full transition-colors duration-500 ${
                      index <= stageIndex ? 'bg-thermal-500' : 'bg-white/15'
                    }`}
                  />
                  <span
                    className={`mt-1.5 block font-mono text-[8px] uppercase tracking-[0.14em] transition-colors duration-500 ${
                      index === stageIndex ? 'text-slate-200' : 'text-slate-600'
                    }`}
                  >
                    {item.label}
                  </span>
                </li>
              ))}
            </ol>
          ) : (
            <Segmented
              ariaLabel="Model stage"
              items={STAGES.map((item, index) => ({ value: item.value, label: item.label }))}
              value={String(Math.round(manual * 3))}
              onValueChange={(value) => setManual(Number(value) / 3)}
              className="pointer-events-auto self-start"
            />
          )}
          <p className="font-mono text-[8px] uppercase tracking-[0.16em] text-slate-600">
            Not satellite-derived geometry or measurements
          </p>
        </div>
      </div>

      <p className="sr-only">
        Illustrative isometric city model with four stages: surface, thermal,
        environmental signals and cooling interventions. It is not a satellite
        image and shows no measured temperatures.
      </p>
    </div>
  )
}
