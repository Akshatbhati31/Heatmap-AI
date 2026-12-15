import { Leaf, Sparkles, Thermometer, Wind } from 'lucide-react'
import { motion, useReducedMotion } from 'framer-motion'
import ParticleField from './ParticleField'

const BACK_BUILDINGS = [
  { left: '7%', width: '8%', height: '20%', delay: 0.12, bottom: '26%' },
  { left: '17%', width: '6%', height: '27%', delay: 0.2, bottom: '26%' },
  { left: '31%', width: '9%', height: '18%', delay: 0.08, bottom: '26%' },
  { left: '45%', width: '7%', height: '24%', delay: 0.26, bottom: '26%' },
  { left: '58%', width: '8%', height: '21%', delay: 0.16, bottom: '26%' },
  { left: '72%', width: '7%', height: '29%', delay: 0.3, bottom: '26%' },
  { left: '84%', width: '9%', height: '19%', delay: 0.2, bottom: '26%' },
]

const FRONT_BUILDINGS = [
  { left: '5%', width: '10%', height: '26%', delay: 0.28, hot: false, antenna: false },
  { left: '16%', width: '12%', height: '39%', delay: 0.36, hot: false, antenna: true },
  { left: '29%', width: '9%', height: '30%', delay: 0.3, hot: true, antenna: false },
  { left: '39%', width: '13%', height: '50%', delay: 0.42, hot: true, antenna: true },
  { left: '53%', width: '10%', height: '34%', delay: 0.34, hot: false, antenna: false },
  { left: '64%', width: '12%', height: '44%', delay: 0.48, hot: true, antenna: true },
  { left: '77%', width: '9%', height: '28%', delay: 0.38, hot: false, antenna: false },
  { left: '87%', width: '9%', height: '36%', delay: 0.52, hot: false, antenna: true },
]

const HEAT_BLOBS = [
  { left: '8%', bottom: '27%', width: '210px', height: '130px', delay: '0s' },
  { left: '34%', bottom: '30%', width: '250px', height: '170px', delay: '-2s' },
  { left: '62%', bottom: '26%', width: '220px', height: '150px', delay: '-4s' },
  { left: '76%', bottom: '34%', width: '160px', height: '120px', delay: '-1.2s' },
]

export default function HeroCity() {
  const reduceMotion = useReducedMotion()

  return (
    <motion.div
      className="relative mx-auto w-full max-w-[620px]"
      initial={reduceMotion ? false : { opacity: 0, scale: 0.975, y: 16 }}
      animate={{ opacity: 1, scale: 1, y: 0 }}
      transition={{ duration: 0.9, delay: 0.25, ease: [0.16, 1, 0.3, 1] }}
    >
      <div className="absolute -inset-8 -z-10 rounded-full bg-frost-500/[0.06] blur-3xl" />
      <div
        className="hero-scene"
        aria-hidden="true"
        style={{ aspectRatio: '1 / 1.02' }}
      >
        <ParticleField count={34} />

        <div className="absolute left-5 top-5 z-[7] flex items-center gap-2 font-mono text-[9px] uppercase tracking-[0.18em] text-slate-500">
          <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
          Demo thermal scene
        </div>
        <div className="absolute right-5 top-5 z-[7] font-mono text-[9px] uppercase tracking-[0.18em] text-slate-600">
          28.61°N / 77.20°E
        </div>

        <div className="hero-floor" />

        {HEAT_BLOBS.map((blob) => (
          <span
            key={`${blob.left}-${blob.bottom}`}
            className="hero-heat"
            style={{
              left: blob.left,
              bottom: blob.bottom,
              width: blob.width,
              height: blob.height,
              animationDelay: blob.delay,
            }}
          />
        ))}

        <div className="hero-ring" style={{ width: '74%', height: '74%', left: '13%', bottom: '-8%' }} />
        <div
          className="hero-ring"
          style={{
            width: '92%',
            height: '92%',
            left: '4%',
            bottom: '-17%',
            animationDirection: 'reverse',
            animationDuration: '42s',
          }}
        />

        {BACK_BUILDINGS.map((building, index) => (
          <div
            key={`back-${index}`}
            className="hero-building"
            style={{
              left: building.left,
              width: building.width,
              height: building.height,
              bottom: building.bottom,
              animationDelay: `${building.delay}s`,
              opacity: 0.5,
            }}
          />
        ))}

        {FRONT_BUILDINGS.map((building, index) => (
          <div
            key={`front-${index}`}
            className={`hero-building ${building.hot ? 'is-hot' : ''}`}
            style={{
              left: building.left,
              width: building.width,
              height: building.height,
              animationDelay: `${building.delay}s`,
            }}
          >
            {building.antenna && <span className="hero-antenna" />}
          </div>
        ))}

        <div className="hero-scanline" />

        <div className="hero-chip left-4 top-[21%] sm:left-5">
          <div className="flex items-center gap-2">
            <span className="grid h-7 w-7 place-items-center rounded-md bg-thermal-500/15 text-thermal-300">
              <Thermometer size={13} />
            </span>
            <div>
              <p className="font-mono text-[8px] uppercase tracking-[0.14em] text-slate-500">
                Surface heat
              </p>
              <p className="font-mono text-xs text-thermal-300">42.3°C · high</p>
            </div>
          </div>
        </div>

        <div className="hero-chip right-4 top-[30%] hidden sm:block">
          <div className="flex items-center gap-2">
            <span className="grid h-7 w-7 place-items-center rounded-md bg-emerald-400/10 text-emerald-300">
              <Leaf size={13} />
            </span>
            <div>
              <p className="font-mono text-[8px] uppercase tracking-[0.14em] text-slate-500">
                NDVI
              </p>
              <p className="font-mono text-xs text-emerald-300">0.08 · sparse</p>
            </div>
          </div>
        </div>

        <div className="hero-chip bottom-[23%] left-[6%] hidden sm:block">
          <div className="flex items-center gap-2">
            <span className="grid h-7 w-7 place-items-center rounded-md bg-frost-400/10 text-frost-300">
              <Wind size={13} />
            </span>
            <div>
              <p className="font-mono text-[8px] uppercase tracking-[0.14em] text-slate-500">
                Priority score
              </p>
              <p className="font-mono text-xs text-frost-300">88 / 100</p>
            </div>
          </div>
        </div>

        <div className="hero-chip bottom-[18%] right-[5%]">
          <div className="flex items-center gap-2">
            <span className="grid h-7 w-7 place-items-center rounded-md bg-white/[0.05] text-slate-300">
              <Sparkles size={13} />
            </span>
            <div>
              <p className="font-mono text-[8px] uppercase tracking-[0.14em] text-slate-500">
                Cooling actions
              </p>
              <p className="font-mono text-xs text-slate-300">04 ranked</p>
            </div>
          </div>
        </div>

        <div className="absolute inset-x-5 bottom-4 z-[7] flex items-center justify-between gap-3 border-t border-white/[0.07] pt-3">
          <span className="font-mono text-[8px] uppercase tracking-[0.18em] text-slate-600">
            Synthetic visualisation
          </span>
          <span className="font-mono text-[8px] uppercase tracking-[0.18em] text-slate-600">
            Not satellite data
          </span>
        </div>
      </div>

      <div className="mt-4 flex items-center justify-center gap-2 font-mono text-[9px] uppercase tracking-[0.2em] text-slate-600">
        <span className="h-1 w-1 rounded-full bg-thermal-500" />
        Thermal signals · environmental indices · intervention ranking
      </div>
    </motion.div>
  )
}
