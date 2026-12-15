import { useEffect } from 'react'

/**
 * Lenis smooth scrolling, scoped to the calling route. Skipped for reduced
 * motion and coarse pointers (touch keeps native momentum). Elements marked
 * data-lenis-prevent (map, drawers, inner scroll areas) keep native scroll.
 */
export default function useLenis(enabled = true) {
  useEffect(() => {
    if (!enabled) return undefined
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    const coarse = window.matchMedia('(pointer: coarse)').matches
    if (reduce || coarse) return undefined

    let lenis
    let cancelled = false
    import('lenis').then(({ default: Lenis }) => {
      if (cancelled) return
      lenis = new Lenis({ lerp: 0.1, autoRaf: true, anchors: true })
    })
    return () => {
      cancelled = true
      lenis?.destroy()
    }
  }, [enabled])
}
