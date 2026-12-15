import axios from 'axios'

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || 'http://localhost:8000'

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  headers: { 'Content-Type': 'application/json' },
})

export async function analyzeCity({ city = 'Demo City', dataMode = 'demo', signal } = {}) {
  const { data } = await client.post(
    '/api/v1/analyze',
    { city, data_mode: dataMode },
    { signal, timeout: dataMode === 'live' ? 180000 : 60000 },
  )
  return data
}

export async function getHealth() {
  const { data } = await client.get('/health')
  return data
}

export function toApiErrorMessage(error) {
  if (!error?.response) {
    if (
      error?.code === 'ERR_CANCELED' ||
      error?.name === 'AbortError' ||
      error?.name === 'CanceledError'
    ) {
      return 'Request cancelled.'
    }
    if (error?.code === 'ECONNABORTED') {
      return 'The analysis request timed out. The upstream services may be starting up.'
    }
    return import.meta.env.DEV
      ? `Cannot reach the analysis API at ${API_BASE_URL}. Start the scoring service on port 8000, then retry.`
      : 'Cannot reach the analysis service. Retry in a moment.'
  }

  const status = error.response.status
  const detail = error.response.data?.detail

  if (Array.isArray(detail)) {
    return detail
      .map((item) => item?.msg ?? 'Invalid request')
      .join(' · ')
  }

  if (typeof detail === 'string' && detail.trim()) {
    return `Analysis failed (HTTP ${status}): ${detail}`
  }

  if (status === 502 || status === 504) {
    return import.meta.env.DEV
      ? `The geospatial service is unavailable through the analysis API (HTTP ${status}). Check port 8001.`
      : `The zone data service is unavailable (HTTP ${status}). Retry in a moment.`
  }

  return `Analysis failed with HTTP ${status}. Check the backend logs.`
}
