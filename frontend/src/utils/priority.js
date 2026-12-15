// Heat-priority encoding. A sequential, colour-blind-safe-ish ramp from
// sage (low) to vermilion (critical); every use also carries a text label.
export const PRIORITY_META = {
  critical: {
    label: 'Critical',
    rank: 4,
    text: 'text-heat-ink-critical',
    dot: 'bg-heat-critical',
    mapColor: '#B42E1C',
    ringColor: '#B42E1C',
    pattern: 'solid',
  },
  high: {
    label: 'High',
    rank: 3,
    text: 'text-heat-ink-high',
    dot: 'bg-heat-high',
    mapColor: '#D9622A',
    ringColor: '#D9622A',
    pattern: 'solid',
  },
  moderate: {
    label: 'Moderate',
    rank: 2,
    text: 'text-heat-ink-moderate',
    dot: 'bg-heat-moderate',
    mapColor: '#D6A23A',
    ringColor: '#C99430',
    pattern: 'solid',
  },
  low: {
    label: 'Low',
    rank: 1,
    text: 'text-heat-ink-low',
    dot: 'bg-heat-low',
    mapColor: '#5A8C84',
    ringColor: '#5A8C84',
    pattern: 'solid',
  },
}

export const PRIORITY_ORDER = ['critical', 'high', 'moderate', 'low']

// Action priority and driver severity are separate scales from zone priority, so
// they are drawn in neutral ink with a bar count. The heat ramp above is reserved
// for zone priority only.
export const ACTION_PRIORITY_META = {
  high: { label: 'High action priority', short: 'High', text: 'text-ink', dot: 'bg-ink', bars: 3 },
  medium: { label: 'Medium action priority', short: 'Medium', text: 'text-ink-2', dot: 'bg-ink-2', bars: 2 },
  low: { label: 'Low action priority', short: 'Low', text: 'text-ink-3', dot: 'bg-ink-3', bars: 1 },
}

export const SEVERITY_META = {
  high: { label: 'High severity', dot: 'bg-ink', text: 'text-ink', bars: 3 },
  moderate: { label: 'Moderate severity', dot: 'bg-ink-2', text: 'text-ink-2', bars: 2 },
  low: { label: 'Low severity', dot: 'bg-ink-3', text: 'text-ink-3', bars: 1 },
}

export function getPriorityMeta(level) {
  return PRIORITY_META[level] ?? PRIORITY_META.low
}

export function getActionPriorityMeta(level) {
  return ACTION_PRIORITY_META[level] ?? ACTION_PRIORITY_META.low
}

export function getSeverityMeta(level) {
  return SEVERITY_META[level] ?? SEVERITY_META.low
}
