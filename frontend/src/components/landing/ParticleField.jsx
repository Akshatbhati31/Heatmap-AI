import { useMemo } from 'react'

function seededRandom(seed) {
  let value = seed
  return () => {
    value |= 0
    value = (value + 0x6d2b79f5) | 0
    let t = Math.imul(value ^ (value >>> 15), 1 | value)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

export default function ParticleField({ count = 30, className = '' }) {
  const particles = useMemo(() => {
    const random = seededRandom(20260715)
    return Array.from({ length: count }, (_, index) => ({
      id: index,
      x: `${random() * 100}%`,
      y: `${random() * 86}%`,
      size: `${1 + random() * 2.2}px`,
      duration: `${7 + random() * 12}s`,
      delay: `${-random() * 12}s`,
      drift: `${(random() - 0.5) * 36}px`,
    }))
  }, [count])

  return (
    <div
      className={`pointer-events-none absolute inset-0 overflow-hidden ${className}`}
      aria-hidden="true"
    >
      {particles.map((particle) => (
        <span
          key={particle.id}
          className="particle"
          style={{
            '--x': particle.x,
            '--y': particle.y,
            '--size': particle.size,
            '--duration': particle.duration,
            '--delay': particle.delay,
            '--drift': particle.drift,
          }}
        />
      ))}
    </div>
  )
}
