import { useEffect, useState } from 'react'
import { useReducedMotion } from 'framer-motion'
import { formatNumber } from '../utils/format'

export function useCountUp(value, { decimals = 0, duration = 900 } = {}) {
  const reduceMotion = useReducedMotion()
  const target = Number(value) || 0
  const [display, setDisplay] = useState(reduceMotion ? target : 0)

  useEffect(() => {
    if (reduceMotion) {
      setDisplay(target)
      return undefined
    }

    let frame
    const start = performance.now()
    const from = 0

    const tick = (now) => {
      const progress = Math.min((now - start) / duration, 1)
      const eased = 1 - Math.pow(1 - progress, 3)
      setDisplay(from + (target - from) * eased)
      if (progress < 1) frame = requestAnimationFrame(tick)
    }

    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [target, duration, reduceMotion])

  return formatNumber(display, decimals)
}
