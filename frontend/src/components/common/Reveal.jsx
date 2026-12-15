import { motion, useReducedMotion } from 'framer-motion'

const OFFSETS = {
  up: { x: 0, y: 18 },
  down: { x: 0, y: -18 },
  left: { x: 20, y: 0 },
  right: { x: -20, y: 0 },
}

/**
 * In-view reveal.
 * Adapted from MagicUI "blur-fade" (MIT): motion/react swapped for the
 * framer-motion already in the project, variants collapsed into one
 * component, polymorphic `as`, blur reduced to a short settle.
 */
export default function Reveal({
  as = 'div',
  children,
  className,
  delay = 0,
  duration = 0.6,
  direction = 'up',
  once = true,
  amount = 0.25,
  blur = '4px',
}) {
  const reduceMotion = useReducedMotion()
  const offset = OFFSETS[direction] ?? OFFSETS.up
  const Tag = as

  if (reduceMotion) return <Tag className={className}>{children}</Tag>

  const MotionTag = motion[as] ?? motion.div
  return (
    <MotionTag
      className={className ? `reveal ${className}` : 'reveal'}
      initial={{ opacity: 0, x: offset.x, y: offset.y, filter: `blur(${blur})` }}
      whileInView={{ opacity: 1, x: 0, y: 0, filter: 'blur(0px)' }}
      viewport={{ once, amount }}
      transition={{ duration, delay, ease: [0.16, 1, 0.3, 1] }}
    >
      {children}
    </MotionTag>
  )
}
