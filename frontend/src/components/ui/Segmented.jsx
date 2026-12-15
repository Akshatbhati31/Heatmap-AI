import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { cn } from '../../utils/cn'

const SPRING = { type: 'spring', stiffness: 420, damping: 34, mass: 0.9 }

const SIZES = {
  sm: 'min-h-[30px] px-3 text-xs',
  md: 'min-h-[36px] px-4 text-[13px]',
}

const TONES = {
  light: {
    track: 'bg-plaster-2 border border-line-soft',
    thumb: 'bg-paper shadow-[0_1px_0_rgba(255,255,255,0.9)_inset,0_1px_2px_rgba(17,24,27,0.12),0_4px_10px_-6px_rgba(17,24,27,0.35)]',
    on: 'text-ink',
    off: 'text-ink-3 hover:text-ink',
  },
  glass: {
    track: 'bg-transparent',
    thumb: 'bg-ink shadow-[0_1px_0_rgba(255,255,255,0.12)_inset,0_6px_14px_-8px_rgba(17,24,27,0.8)]',
    on: 'text-paper',
    off: 'text-ink-2 hover:text-ink',
  },
  night: {
    track: 'bg-night-3 border border-night-line',
    thumb: 'bg-night-text shadow-[0_6px_14px_-8px_rgba(0,0,0,0.8)]',
    on: 'text-night',
    off: 'text-night-muted hover:text-night-text',
  },
}

/**
 * Segmented control with a sliding thumb.
 * Adapted from Cult UI "halo-segmented" (MIT): Base UI primitives dropped for
 * plain buttons, thumb measured instead of layout-animated, gradient rim
 * replaced by solid Survey Plate tones (light, glass, night).
 */
export default function Segmented({
  items,
  value: valueProp,
  defaultValue,
  onValueChange,
  className,
  ariaLabel = 'View options',
  size = 'md',
  tone = 'light',
}) {
  const palette = TONES[tone] ?? TONES.light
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
        'relative inline-flex max-w-full rounded-full p-1',
        palette.track,
        className,
      )}
    >
      <div ref={trackRef} className="relative flex min-w-0 items-center">
        <motion.span
          aria-hidden="true"
          className={cn('pointer-events-none absolute inset-y-0 left-0 rounded-full', palette.thumb)}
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
                'relative z-10 inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-full font-medium transition-colors duration-200',
                SIZES[size] ?? SIZES.md,
                active ? palette.on : palette.off,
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
