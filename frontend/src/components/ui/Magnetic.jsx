import { useRef, useState } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { cn } from '../../utils/cn'

/**
 * Subtle magnetic hover: the child drifts a few pixels toward the pointer.
 * Coarse pointers and reduced-motion users get a plain wrapper.
 */
export default function Magnetic({ children, className, strength = 8, as = 'div' }) {
  const ref = useRef(null)
  const reduceMotion = useReducedMotion()
  const [offset, setOffset] = useState({ x: 0, y: 0 })

  const enabled =
    !reduceMotion &&
    typeof window !== 'undefined' &&
    window.matchMedia?.('(hover: hover) and (pointer: fine)').matches

  const MotionTag = motion[as] ?? motion.div

  const onPointerMove = (event) => {
    if (!enabled || !ref.current) return
    const rect = ref.current.getBoundingClientRect()
    const x = (event.clientX - rect.left - rect.width / 2) / (rect.width / 2)
    const y = (event.clientY - rect.top - rect.height / 2) / (rect.height / 2)
    setOffset({ x: x * strength, y: y * strength })
  }

  const reset = () => setOffset({ x: 0, y: 0 })

  return (
    <MotionTag
      ref={ref}
      className={cn('inline-block', className)}
      onPointerMove={onPointerMove}
      onPointerLeave={reset}
      onBlur={reset}
      animate={offset}
      transition={{ type: 'spring', stiffness: 260, damping: 22, mass: 0.6 }}
    >
      {children}
    </MotionTag>
  )
}
