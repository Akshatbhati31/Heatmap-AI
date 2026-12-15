import Reveal from '../common/Reveal'
import { THERMAL_STEPS } from './stageMath'

const NOTES = [
  'Sun-exposed roofs absorb heat and radiate it back out.',
  'Asphalt and paving store heat and release it into the evening.',
  'Tree canopy shades the ground and cools it through evapotranspiration.',
  'Open water stays comparatively cool.',
  'A sensor above reads the surface. The air temperature people feel at street level is a different measurement.',
]

function Marker({ x, y, n }) {
  return (
    <g>
      <circle cx={x} cy={y} r="13" fill="#11181B" />
      <text x={x} y={y + 4.5} textAnchor="middle" fontFamily="IBM Plex Mono" fontSize="13" fill="#F6F7F6">
        {n}
      </text>
    </g>
  )
}

/** Street cross-section. Relative heat only: no temperatures are implied. */
function CrossSection() {
  const [cool, , mid, warm, hot, hottest] = THERMAL_STEPS
  return (
    <svg viewBox="0 0 1000 430" className="h-auto w-full" role="img" aria-labelledby="xs-title xs-desc">
      <title id="xs-title">Street cross-section showing where surfaces gain and lose heat</title>
      <desc id="xs-desc">
        A building roof and asphalt street are marked hottest, grass under a tree is cooler, and a
        river is coolest. A sensor above measures the surface; a person at street level experiences
        air temperature.
      </desc>

      {/* sky reference lines */}
      <line x1="0" y1="350" x2="1000" y2="350" stroke="#11181B" strokeWidth="1.5" />

      {/* sun and rays */}
      <circle cx="96" cy="58" r="24" fill="#D6A23A" />
      {[
        [126, 78, 200, 128],
        [122, 86, 360, 330],
        [112, 92, 300, 330],
      ].map(([x1, y1, x2, y2]) => (
        <line key={`${x2}-${y2}`} x1={x1} y1={y1} x2={x2} y2={y2} stroke="#D6A23A" strokeWidth="1.5" strokeDasharray="2 6" />
      ))}

      {/* building A */}
      <rect x="60" y="130" width="170" height="220" fill="#F6F7F6" stroke="#11181B" strokeWidth="1.5" />
      <rect x="230" y="130" width="18" height="220" fill="#D3D9D7" stroke="#11181B" strokeWidth="1.5" />
      {[0, 1, 2, 3].map((row) =>
        [0, 1, 2].map((col) => (
          <rect key={`${row}-${col}`} x={84 + col * 48} y={160 + row * 44} width="24" height="22" fill="#DFE3E1" />
        )),
      )}
      <rect x="60" y="122" width="188" height="8" fill={hottest} />

      {/* street */}
      <rect x="248" y="350" width="262" height="14" fill="#384347" />
      <rect x="248" y="342" width="262" height="8" fill={hot} />
      <rect x="260" y="352" width="30" height="3" fill="#F6F7F6" />
      <rect x="340" y="352" width="30" height="3" fill="#F6F7F6" />
      <rect x="420" y="352" width="30" height="3" fill="#F6F7F6" />

      {/* person, 1.5 m reference */}
      <circle cx="476" cy="286" r="9" fill="#11181B" />
      <rect x="469" y="297" width="14" height="45" rx="5" fill="#11181B" />
      <line x1="440" y1="286" x2="512" y2="286" stroke="#11181B" strokeDasharray="3 4" />

      {/* tree on grass */}
      <rect x="510" y="342" width="190" height="8" fill={mid} />
      <rect x="510" y="350" width="190" height="14" fill="#6F9A62" />
      <rect x="598" y="250" width="12" height="92" fill="#56636A" />
      <circle cx="604" cy="222" r="66" fill="#3E7247" />
      <circle cx="560" cy="246" r="34" fill="#3E7247" />
      <circle cx="650" cy="244" r="38" fill="#3E7247" />

      {/* water */}
      <rect x="700" y="358" width="170" height="40" fill="#A7BABB" />
      <rect x="700" y="350" width="170" height="8" fill={cool} />
      <path d="M720 372h30M780 380h30M830 370h20" stroke="#F6F7F6" strokeWidth="2" />

      {/* building B */}
      <rect x="870" y="210" width="100" height="140" fill="#F6F7F6" stroke="#11181B" strokeWidth="1.5" />
      <rect x="870" y="202" width="100" height="8" fill={warm} />

      {/* sensor */}
      <g transform="translate(760 40)">
        <rect x="-26" y="-8" width="52" height="16" fill="#11181B" />
        <rect x="-62" y="-5" width="30" height="10" fill="#56636A" />
        <rect x="32" y="-5" width="30" height="10" fill="#56636A" />
      </g>
      <path d="M760 56 L640 122 M760 56 L790 340" stroke="#11181B" strokeDasharray="5 6" fill="none" />

      <Marker x={154} y={98} n={1} />
      <Marker x={380} y={392} n={2} />
      <Marker x={604} y={392} n={3} />
      <Marker x={786} y={418 - 6} n={4} />
      <Marker x={820} y={40} n={5} />
    </svg>
  )
}

export default function ProblemSection() {
  return (
    <section className="border-t border-line bg-plaster">
      <div className="mx-auto max-w-[1440px] px-4 py-20 sm:px-6 lg:px-10 lg:py-28">
        <div className="grid gap-10 lg:grid-cols-[1fr_1fr] lg:gap-20">
          <Reveal>
            <p className="kicker">The problem</p>
            <h2 className="display-lg mt-4 max-w-[13ch] text-balance">Cities store heat in their surfaces.</h2>
          </Reveal>
          <Reveal delay={0.06} className="space-y-5 text-[1.0625rem] leading-relaxed text-ink-2 lg:pt-10">
            <p>
              Roofs, roads and car parks absorb sunlight through the day and release it slowly. Where
              canopy and water are scarce, there is little shade or evaporation to offset it. The
              result is a patchwork: blocks a short walk apart can run very differently hot.
            </p>
            <p>
              Satellites see that patchwork as land-surface temperature. It is a useful screening
              signal for deciding where to look first. It is not the air temperature people feel, and
              Heatmap AI never presents it as one.
            </p>
          </Reveal>
        </div>

        <Reveal delay={0.04} className="mt-14 rounded-[18px] border border-line bg-paper p-4 sm:p-8">
          <CrossSection />
          <div className="mt-6 grid gap-6 border-t border-line pt-6 md:grid-cols-[auto_1fr] md:gap-10">
            <div>
              <p className="text-sm font-semibold text-ink">Relative surface heat</p>
              <div className="mt-2 flex h-2.5 w-48 overflow-hidden rounded-sm" aria-hidden="true">
                {THERMAL_STEPS.map((color) => (
                  <span key={color} className="flex-1" style={{ background: color }} />
                ))}
              </div>
              <div className="mt-1 flex w-48 justify-between text-xs text-ink-3">
                <span>Cooler</span>
                <span>Hotter</span>
              </div>
              <p className="mt-3 max-w-[24ch] text-xs leading-relaxed text-ink-3">Explanatory drawing. No temperatures are implied.</p>
            </div>
            <ol className="grid gap-x-10 gap-y-3 sm:grid-cols-2">
              {NOTES.map((note, index) => (
                <li key={note} className="flex gap-3 text-[15px] leading-snug text-ink-2">
                  <span className="num grid h-6 w-6 shrink-0 place-items-center rounded-full bg-ink text-xs text-paper">
                    {index + 1}
                  </span>
                  {note}
                </li>
              ))}
            </ol>
          </div>
        </Reveal>
      </div>
    </section>
  )
}
