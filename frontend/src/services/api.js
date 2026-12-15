import axios from 'axios'

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || 'http://localhost:8000'

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 60000,
  headers: { 'Content-Type': 'application/json' },
})

export async function analyzeCity({ city = 'Demo City', dataMode = 'demo' } = {}) {
  const { data } = await client.post('/api/v1/analyze', {
    city,
    data_mode: dataMode,
  })
  return data
}

export async function getHealth() {
  const { data } = await client.get('/health')
  return data
}

export function toApiErrorMessage(error) {
  if (!error?.response) {
    if (error?.code === 'ECONNABORTED') {
      return 'The analysis request timed out. The upstream services may be starting up.'
    }
    return `Cannot reach the ML & AI API at ${API_BASE_URL}. Start it on port 8000, then retry.`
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
    return `The geospatial service is unavailable through the ML & AI API (HTTP ${status}). Check port 8001.`
  }

  return `Analysis failed with HTTP ${status}. Check the backend logs.`
}
