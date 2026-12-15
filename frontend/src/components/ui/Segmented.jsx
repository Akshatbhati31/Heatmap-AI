import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { cn } from '../../utils/cn'

const SPRING = { type: 'spring', stiffness: 420, damping: 34, mass: 0.9 }

const SIZES = {
  sm: 'px-2.5 py-1 text-[10px]',
  md: 'px-3.5 py-1.5 text-[11px]',
}

/**
 * Segmented control with a sliding thumb.
 * Adapted from Cult UI "halo-segmented" (MIT): Base UI primitives dropped for
 * plain buttons, frosted gradient rim kept, thumb measured instead of layout-animated.
 */
export default function Segmented({
  items,
  value: valueProp,
  defaultValue,
  onValueChange,
  className,
  ariaLabel = 'View options',
  size = 'md',
}) {
  const reduceMotion = useReducedMotion()
  const trackRef = useRef(null)
  const itemRefs = useRef(new Map())
  const [thumb, setThumb] = useState({ x: 0, width: 0 })

  const isControlled = valueProp !== undefined
  const [uncontrolled, setUncontrolled] = useState(defaultValue ?? items[0]?.value ?? '')
  const selected = isControlled ? valueProp : uncontrolled

  const select = useCallback(
    (next) => {
      if (!isControlled) setUncontrolled(next)
      onValueChange?.(next)
    },
    [isControlled, onValueChange],
  )

  const measure = useCallback(() => {
    const track = trackRef.current
    const active = selected ? itemRefs.current.get(selected) : undefined
    if (!(track && active)) {
      setThumb({ x: 0, width: 0 })
      return
    }
    const trackBox = track.getBoundingClientRect()
    const itemBox = active.getBoundingClientRect()
    setThumb({ x: itemBox.left - trackBox.left, width: itemBox.width })
  }, [selected])

  useLayoutEffect(() => {
    measure()
  }, [measure])

  useLayoutEffect(() => {
    const track = trackRef.current
    if (!track || typeof ResizeObserver === 'undefined') return undefined
    const observer = new ResizeObserver(measure)
    observer.observe(track)
    return () => observer.disconnect()
  }, [measure])

  const onKeyDown = (event) => {
    const step = event.key === 'ArrowRight' || event.key === 'ArrowDown' ? 1 : event.key === 'ArrowLeft' || event.key === 'ArrowUp' ? -1 : 0
    if (!step) return
    event.preventDefault()
    const enabled = items.filter((item) => !item.disabled)
    if (!enabled.length) return
    const current = enabled.findIndex((item) => item.value === selected)
    const next = enabled[(current + step + enabled.length) % enabled.length]
    select(next.value)
    itemRefs.current.get(next.value)?.focus()
  }

  return (
    <div
      role="group"
      aria-label={ariaLabel}
      onKeyDown={onKeyDown}
      className={cn(
        'relative inline-flex max-w-full rounded-full border border-white/[0.09] bg-white/[0.025] p-1 backdrop-blur-md',
        className,
      )}
    >
      <div ref={trackRef} className="relative flex min-w-0 items-center">
        <motion.span
          aria-hidden="true"
          className="pointer-events-none absolute inset-y-0 left-0 rounded-full border border-white/[0.1] bg-gradient-to-b from-white/[0.09] to-white/[0.02] shadow-[0_1px_0_rgba(255,255,255,0.08)_inset,0_6px_18px_-10px_rgba(0,0,0,0.8)]"
          initial={false}
          animate={{ x: thumb.x, width: thumb.width }}
          transition={reduceMotion ? { duration: 0 } : SPRING}
        />
        {items.map((item) => {
          const active = item.value === selected
          return (
            <button
              key={item.value}
              ref={(node) => {
                if (node) itemRefs.current.set(item.value, node)
                else itemRefs.current.delete(item.value)
              }}
              type="button"
              disabled={item.disabled}
              aria-pressed={active}
              tabIndex={active ? 0 : -1}
              onClick={() => select(item.value)}
              className={cn(
                'relative z-10 inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-full font-mono uppercase tracking-[0.12em] transition-colors duration-200',
                SIZES[size] ?? SIZES.md,
                active ? 'text-white' : 'text-slate-500 hover:text-slate-200',
                item.disabled && 'cursor-not-allowed opacity-40',
              )}
            >
              {item.icon}
              {item.label}
            </button>
          )
        })}
      </div>
    </div>
  )
}
