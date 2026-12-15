import { useEffect, useRef, useState } from 'react'
import { useReducedMotion } from 'framer-motion'
import { cn } from '../../utils/cn'

function hasWebGL() {
  try {
    const canvas = document.createElement('canvas')
    // three.js r163+ renders through WebGL 2 only.
    const gl = canvas.getContext('webgl2')
    // Release the probe context so it does not count against the browser's context limit.
    gl?.getExtension('WEBGL_lose_context')?.loseContext()
    return Boolean(gl)
  } catch {
    return false
  }
}

function IsoBlock({ x, y, w, h, top, left, right }) {
  const base = [
    [x - w, y],
    [x, y + w / 2],
    [x + w, y],
    [x, y - w / 2],
  ]
  const topFace = base.map(([bx, by]) => `${bx},${by - h}`).join(' ')
  const l = `${base[0][0]},${base[0][1] - h} ${base[1][0]},${base[1][1] - h} ${base[1][0]},${base[1][1]} ${base[0][0]},${base[0][1]}`
  const r = `${base[1][0]},${base[1][1] - h} ${base[2][0]},${base[2][1] - h} ${base[2][0]},${base[2][1]} ${base[1][0]},${base[1][1]}`
  return (
    <g>
      <polygon points={l} fill={left} />
      <polygon points={r} fill={right} />
      <polygon points={topFace} fill={top} />
    </g>
  )
}

/** Static drawing used when WebGL is unavailable. */
function StaticModel() {
  const blocks = [
    [140, 200, 22, 30],
    [180, 186, 20, 72],
    [222, 202, 24, 46],
    [262, 188, 18, 96],
    [300, 206, 22, 34],
    [200, 228, 22, 22],
    [244, 232, 20, 28],
  ]
  return (
    <svg viewBox="0 0 440 320" className="absolute inset-0 h-full w-full" aria-hidden="true">
      <polygon points="220,300 40,210 220,120 400,210" fill="#D7DCDA" />
      <polygon points="40,210 220,300 220,312 40,222" fill="#2A3235" />
      <polygon points="220,300 400,210 400,222 220,312" fill="#384347" />
      {blocks.map(([x, y, w, h]) => (
        <IsoBlock key={`${x}-${y}`} x={x} y={y} w={w} h={h} top="#F6F7F6" left="#D3D9D7" right="#E3E7E5" />
      ))}
      {[
        [92, 214],
        [104, 222],
        [80, 222],
        [330, 232],
        [342, 224],
      ].map(([cx, cy]) => (
        <circle key={`${cx}`} cx={cx} cy={cy - 8} r="7" fill="#C6D1C1" />
      ))}
    </svg>
  )
}

/**
 * Lazy Three.js host. The scene module (and three itself) load only when this
 * mounts; the canvas is transparent so the section colour shows through.
 */
export default function HeroCity({ progress = 0, className }) {
  const frameRef = useRef(null)
  const canvasRef = useRef(null)
  const sceneRef = useRef(null)
  const progressRef = useRef(progress)
  const [state, setState] = useState('loading')
  const reduceMotion = useReducedMotion()
  progressRef.current = progress

  useEffect(() => {
    if (!hasWebGL()) {
      setState('fallback')
      return undefined
    }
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
        setState('ready')
      })
      .catch(() => !cancelled && setState('fallback'))
    return () => {
      cancelled = true
      instance?.dispose()
      sceneRef.current = null
    }
  }, [reduceMotion])

  useEffect(() => {
    sceneRef.current?.setProgress(progress)
  }, [progress])

  return (
    <div ref={frameRef} className={cn('h-full w-full', className || 'relative')}>
      <canvas
        ref={canvasRef}
        className={cn('absolute inset-0 h-full w-full transition-opacity duration-700', state === 'ready' ? 'opacity-100' : 'opacity-0')}
        aria-hidden="true"
      />
      {state === 'fallback' && <StaticModel />}
      <p className="sr-only">
        Illustrative architectural model of a fictional district with a river, parks and a dense
        core. It is not satellite-derived and shows no measured temperatures.
      </p>
    </div>
  )
}
