function finiteNumber(value) {
  if (value === null || value === undefined) return null
  if (typeof value === 'string' && value.trim() === '') return null
  const numeric = Number(value)
  return Number.isFinite(numeric) ? numeric : null
}

export function formatNumber(value, decimals = 0) {
  const numeric = finiteNumber(value)
  if (numeric === null) return '—'
  return numeric.toLocaleString(undefined, {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  })
}

export function formatTemp(value, decimals = 1) {
  const numeric = finiteNumber(value)
  if (numeric === null) return '—'
  return `${numeric.toFixed(decimals)}°C`
}

export function formatIndex(value) {
  const numeric = finiteNumber(value)
  if (numeric === null) return '—'
  return numeric.toFixed(2)
}

export function formatPercent(value, decimals = 0) {
  const numeric = finiteNumber(value)
  if (numeric === null) return '—'
  return `${numeric.toFixed(decimals)}%`
}

export function formatDateTime(value) {
  if (!value) return 'Not available'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

export function shortZoneName(name = '') {
  return name.split('·')[0].trim()
}

export function downloadJson(data, filename) {
  const blob = new Blob([JSON.stringify(data, null, 2)], {
    type: 'application/json;charset=utf-8',
  })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  document.body.appendChild(anchor)
  anchor.click()
  anchor.remove()
  URL.revokeObjectURL(url)
}
