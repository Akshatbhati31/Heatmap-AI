export const PRIORITY_META = {
  critical: {
    label: 'Critical',
    text: 'text-rose-300',
    bg: 'bg-rose-500/10',
    border: 'border-rose-400/30',
    dot: 'bg-rose-400',
    mapColor: '#ff3d2e',
    ringColor: '#ff3d2e',
  },
  high: {
    label: 'High',
    text: 'text-orange-300',
    bg: 'bg-orange-500/10',
    border: 'border-orange-400/30',
    dot: 'bg-orange-400',
    mapColor: '#ff8a4c',
    ringColor: '#ff8a4c',
  },
  moderate: {
    label: 'Moderate',
    text: 'text-amber-200',
    bg: 'bg-amber-400/10',
    border: 'border-amber-300/25',
    dot: 'bg-amber-300',
    mapColor: '#facc15',
    ringColor: '#facc15',
  },
  low: {
    label: 'Low',
    text: 'text-emerald-300',
    bg: 'bg-emerald-400/10',
    border: 'border-emerald-300/25',
    dot: 'bg-emerald-400',
    mapColor: '#34d399',
    ringColor: '#34d399',
  },
}

export const ACTION_PRIORITY_META = {
  high: {
    label: 'High priority',
    text: 'text-orange-200',
    bg: 'bg-orange-500/10',
    border: 'border-orange-400/25',
  },
  medium: {
    label: 'Medium priority',
    text: 'text-amber-200',
    bg: 'bg-amber-400/10',
    border: 'border-amber-300/20',
  },
  low: {
    label: 'Low priority',
    text: 'text-emerald-200',
    bg: 'bg-emerald-400/10',
    border: 'border-emerald-300/20',
  },
}

export function getPriorityMeta(level) {
  return PRIORITY_META[level] ?? PRIORITY_META.low
}

export function getActionPriorityMeta(level) {
  return ACTION_PRIORITY_META[level] ?? ACTION_PRIORITY_META.low
}
