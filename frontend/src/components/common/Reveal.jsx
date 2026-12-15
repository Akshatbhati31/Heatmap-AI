import { motion, useReducedMotion } from 'framer-motion'

const OFFSETS = {
  up: { x: 0, y: 16 },
  down: { x: 0, y: -16 },
  left: { x: 18, y: 0 },
  right: { x: -18, y: 0 },
}

/**
 * In-view blur reveal.
 * Adapted from MagicUI "blur-fade" (MIT): motion/react swapped for the
 * framer-motion already in the project, variants collapsed into one component.
 */
export default function Reveal({
  children,
  className,
  delay = 0,
  duration = 0.55,
  direction = 'up',
  once = true,
  amount = 0.3,
  blur = '7px',
}) {
  const reduceMotion = useReducedMotion()
  const offset = OFFSETS[direction] ?? OFFSETS.up

  if (reduceMotion) {
    return <div className={className}>{children}</div>
  }

  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, x: offset.x, y: offset.y, filter: `blur(${blur})` }}
      whileInView={{ opacity: 1, x: 0, y: 0, filter: 'blur(0px)' }}
      viewport={{ once, amount }}
      transition={{ duration, delay, ease: [0.16, 1, 0.3, 1] }}
    >
      {children}
    </motion.div>
  )
}
