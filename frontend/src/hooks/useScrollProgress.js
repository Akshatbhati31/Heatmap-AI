import { useEffect, useState } from 'react'

/**
 * Normalised 0..1 progress of a tall section while it scrolls past the viewport.
 * Disabled on small screens or when motion is reduced.
 */
export default function useScrollProgress(ref, enabled = true) {
  const [progress, setProgress] = useState(0)

  useEffect(() => {
    if (!enabled) {
      setProgress(0)
      return undefined
    }
    let frame = 0
    const update = () => {
      frame = 0
      const element = ref.current
      if (!element) return
      const rect = element.getBoundingClientRect()
      const total = rect.height - window.innerHeight
      const value = total > 0 ? -rect.top / total : 0
      setProgress(Math.min(1, Math.max(0, value)))
    }
    const onScroll = () => {
      if (!frame) frame = requestAnimationFrame(update)
    }
    update()
    window.addEventListener('scroll', onScroll, { passive: true })
    window.addEventListener('resize', onScroll)
    return () => {
      cancelAnimationFrame(frame)
      window.removeEventListener('scroll', onScroll)
      window.removeEventListener('resize', onScroll)
    }
  }, [ref, enabled])

  return progress
}
