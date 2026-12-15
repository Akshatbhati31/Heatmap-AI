import { useState } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import Reveal from '../common/Reveal'
import Segmented from '../ui/Segmented'

const HEAT = ['#B42E1C', '#D9622A', '#D6A23A', '#5A8C84']
const LINE = '#2C383D'
const PANEL = '#151D21'
const RAISED = '#1E282D'
const TEXT = '#9AA8AC'

function MapSchematic() {
  const zones = [
    [60, 60, 0],
    [190, 60, 0],
    [320, 60, 2],
    [60, 170, 3],
    [190, 170, 1],
    [320, 170, 2],
  ]
  return (
    <svg viewBox="0 0 720 400" className="h-full w-full" aria-hidden="true">
      <rect x="0" y="0" width="720" height="400" rx="14" fill={PANEL} />
      <rect x="20" y="20" width="450" height="360" rx="10" fill="#10181B" />
      {[60, 120, 180, 240, 300, 360].map((y) => (
        <line key={y} x1="20" x2="470" y1={y} y2={y} stroke={LINE} />
      ))}
      {[80, 160, 240, 320, 400].map((x) => (
        <line key={x} x1={x} x2={x} y1="20" y2="380" stroke={LINE} />
      ))}
      {zones.map(([x, y, h], i) => (
        <rect
          key={i}
          x={x}
          y={y}
          width="118"
          height="98"
          rx="8"
          fill={HEAT[h]}
          fillOpacity={i === 0 ? 0.75 : 0.45}
          stroke={i === 0 ? '#E6ECEA' : HEAT[h]}
          strokeWidth={i === 0 ? 2.5 : 1.2}
        />
      ))}
      <rect x="40" y="300" width="150" height="62" rx="10" fill={RAISED} stroke={LINE} />
      {HEAT.slice().reverse().map((c, i) => (
        <rect key={c} x={56 + i * 30} y="322" width="28" height="8" fill={c} />
      ))}
      <rect x="56" y="340" width="90" height="6" rx="3" fill={TEXT} opacity="0.5" />
      <rect x="490" y="20" width="210" height="360" rx="10" fill={RAISED} />
      {[0, 1, 2, 3, 4, 5].map((i) => (
        <g key={i}>
          <rect x="506" y={40 + i * 54} width="178" height="44" rx="8" fill={i === 0 ? '#2C383D' : 'transparent'} />
          <rect x="518" y={52 + i * 54} width="9" height="9" rx="2" fill={HEAT[[0, 0, 1, 2, 2, 3][i]]} />
          <rect x="536" y={52 + i * 54} width="90" height="7" rx="3" fill="#E6ECEA" opacity="0.8" />
          <rect x="536" y={66 + i * 54} width={120 - i * 14} height="5" rx="2" fill={HEAT[[0, 0, 1, 2, 2, 3][i]]} opacity="0.8" />
        </g>
      ))}
    </svg>
  )
}

function DossierSchematic() {
  return (
    <svg viewBox="0 0 720 400" className="h-full w-full" aria-hidden="true">
      <rect x="0" y="0" width="720" height="400" rx="14" fill={PANEL} />
      <rect x="32" y="36" width="250" height="16" rx="4" fill="#E6ECEA" />
      <rect x="32" y="64" width="160" height="8" rx="3" fill={TEXT} opacity="0.6" />
      <circle cx="610" cy="80" r="46" fill="none" stroke={LINE} strokeWidth="10" />
      <path d="M577 113 A46 46 0 1 1 654 95" fill="none" stroke={HEAT[0]} strokeWidth="10" />
      {[0, 1, 2, 3, 4].map((i) => (
        <g key={i}>
          <rect x="32" y={120 + i * 34} width="90" height="8" rx="3" fill={TEXT} opacity="0.7" />
          <rect x="140" y={120 + i * 34} width="300" height="8" rx="4" fill={RAISED} />
          <rect x="140" y={120 + i * 34} width={[262, 250, 232, 276, 246][i]} height="8" rx="4" fill={i === 0 ? HEAT[0] : '#5A6A70'} />
        </g>
      ))}
      <rect x="470" y="150" width="218" height="214" rx="10" fill={RAISED} />
      {[0, 1, 2].map((i) => (
        <g key={i}>
          <rect x="490" y={172 + i * 62} width="10" height="10" rx="2" fill={HEAT[i]} />
          <rect x="510" y={172 + i * 62} width="140" height="8" rx="3" fill="#E6ECEA" opacity="0.8" />
          <rect x="510" y={188 + i * 62} width="160" height="6" rx="3" fill={TEXT} opacity="0.5" />
          <rect x="510" y={200 + i * 62} width="110" height="6" rx="3" fill={TEXT} opacity="0.5" />
        </g>
      ))}
      <rect x="32" y="310" width="408" height="54" rx="10" fill="none" stroke={LINE} strokeDasharray="5 5" />
      <rect x="50" y="330" width="230" height="7" rx="3" fill={TEXT} opacity="0.6" />
    </svg>
  )
}

function PlannerSchematic() {
  return (
    <svg viewBox="0 0 720 400" className="h-full w-full" aria-hidden="true">
      <rect x="0" y="0" width="720" height="400" rx="14" fill={PANEL} />
      {[0, 1, 2].map((i) => (
        <rect key={i} x={32 + i * 120} y="30" width="108" height="30" rx="15" fill={i === 0 ? '#E6ECEA' : RAISED} />
      ))}
      {[0, 1, 2, 3].map((i) => (
        <g key={i}>
          <rect x="32" y={84 + i * 74} width="420" height="62" rx="10" fill={RAISED} />
          <rect x="50" y={100 + i * 74} width="30" height="30" rx="8" fill="#2C383D" />
          <rect x="96" y={102 + i * 74} width="190" height="8" rx="3" fill="#E6ECEA" opacity="0.85" />
          <rect x="96" y={118 + i * 74} width="250" height="6" rx="3" fill={TEXT} opacity="0.5" />
          <rect x="394" y={100 + i * 74} width="42" height="28" rx="14" fill={i < 2 ? '#7CC9B6' : 'transparent'} stroke="#7CC9B6" />
        </g>
      ))}
      <rect x="480" y="30" width="208" height="340" rx="12" fill="#E6ECEA" />
      <rect x="500" y="52" width="110" height="10" rx="3" fill="#11181B" />
      {[0, 1].map((i) => (
        <g key={i}>
          <rect x="500" y={84 + i * 52} width="168" height="40" rx="8" fill="#D3D9D7" />
          <rect x="512" y={98 + i * 52} width="120" height="7" rx="3" fill="#11181B" opacity="0.7" />
        </g>
      ))}
      <rect x="500" y="318" width="168" height="34" rx="17" fill="#11181B" />
    </svg>
  )
}

const VIEWS = {
  map: {
    label: 'Map',
    title: 'A map you can interrogate',
    to: '/dashboard',
    cta: 'Open the dashboard',
    points: [
      'Zone polygons from the API, coloured by heat priority with a text label on every reading',
      'Thermal and action layers, fit-to-zones, and a ranked list that mirrors the map',
      'Select a zone to open its inspector without leaving the map',
    ],
    Art: MapSchematic,
  },
  dossier: {
    label: 'Dossier',
    title: 'A dossier for every zone',
    to: '/dashboard',
    cta: 'Pick a zone on the dashboard',
    points: [
      'All five measurements against the published scoring ranges',
      'Threshold-based drivers with their evidence, not model attributions',
      'Data lineage beside the numbers: source, quality label, acquisition date',
    ],
    Art: DossierSchematic,
  },
  planner: {
    label: 'Planner',
    title: 'A shortlist you can defend',
    to: '/planner',
    cta: 'Open the cooling planner',
    points: [
      'Filter candidate actions by zone, priority and type',
      'Build a working plan that persists on this device',
      'Export the shortlist with its evidence, analysis ID and disclaimer',
    ],
    Art: PlannerSchematic,
  },
}

export default function WorkspaceSection() {
  const [view, setView] = useState('map')
  const reduceMotion = useReducedMotion()
  const current = VIEWS[view]
  const Art = current.Art

  return (
    <section data-tone="night" className="on-night bg-night text-night-text">
      <div className="mx-auto max-w-[1440px] px-4 py-20 sm:px-6 lg:px-10 lg:py-28">
        <Reveal className="flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="kicker text-night-muted">The workspace</p>
            <h2 className="display-lg mt-4 max-w-[14ch] text-night-text">From the map to a plan, in one place.</h2>
          </div>
          <Segmented
            tone="night"
            ariaLabel="Workspace view"
            items={Object.entries(VIEWS).map(([value, item]) => ({ value, label: item.label }))}
            value={view}
            onValueChange={setView}
          />
        </Reveal>

        <div className="mt-12 grid gap-10 lg:grid-cols-[1.5fr_1fr] lg:items-center">
          <div className="relative">
            <AnimatePresence mode="wait" initial={false}>
              <motion.div
                key={view}
                initial={reduceMotion ? false : { opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={reduceMotion ? { opacity: 0 } : { opacity: 0, y: -12 }}
                transition={{ duration: 0.35, ease: [0.16, 1, 0.3, 1] }}
                className="aspect-[18/10] w-full"
              >
                <Art />
              </motion.div>
            </AnimatePresence>
            <p className="mt-3 text-xs text-night-muted">Schematic of the {current.label.toLowerCase()} view, not live data.</p>
          </div>
          <div aria-live="polite">
            <h3 className="text-2xl font-semibold text-night-text" style={{ fontStretch: '108%' }}>
              {current.title}
            </h3>
            <ul className="mt-6 space-y-4">
              {current.points.map((point) => (
                <li key={point} className="flex gap-3 text-[15px] leading-relaxed text-night-muted">
                  <span className="mt-2.5 h-px w-4 shrink-0 bg-night-text" aria-hidden="true" />
                  {point}
                </li>
              ))}
            </ul>
            <Link to={current.to} className="btn btn-light mt-8">
              {current.cta}
              <ArrowRight size={16} />
            </Link>
          </div>
        </div>
      </div>
    </section>
  )
}
