import { createContext, useCallback, useContext, useRef, useState } from 'react'
import { analyzeCity, toApiErrorMessage } from '../services/api'

const AnalysisContext = createContext(null)
const DEFAULT_CITY = 'Demo City'

export function AnalysisProvider({ children }) {
  const [analysis, setAnalysis] = useState(null)
  const [status, setStatus] = useState('idle')
  const [error, setError] = useState(null)
  const inflight = useRef(null)
  const cityRef = useRef(DEFAULT_CITY)

  const analyze = useCallback(async (options = {}) => {
    if (inflight.current) return inflight.current

    const targetCity = options.city ?? cityRef.current
    cityRef.current = targetCity
    setStatus('loading')
    setError(null)

    const request = analyzeCity({ city: targetCity, dataMode: 'demo' })
      .then((data) => {
        setAnalysis(data)
        setStatus('ready')
        return data
      })
      .catch((requestError) => {
        setError(toApiErrorMessage(requestError))
        setStatus('error')
        throw requestError
      })
      .finally(() => {
        inflight.current = null
      })

    inflight.current = request
    return request
  }, [])

  const ensureAnalysis = useCallback(() => {
    if (analysis) return Promise.resolve(analysis)
    return analyze().catch(() => null)
  }, [analysis, analyze])

  const refresh = useCallback(() => {
    return analyze({ city: analysis?.city ?? DEFAULT_CITY }).catch(() => null)
  }, [analysis?.city, analyze])

  const value = {
    analysis,
    status,
    error,
    city: analysis?.city ?? DEFAULT_CITY,
    analyze,
    ensureAnalysis,
    refresh,
    clearError: () => setError(null),
  }

  return <AnalysisContext.Provider value={value}>{children}</AnalysisContext.Provider>
}

export function useAnalysis() {
  const context = useContext(AnalysisContext)
  if (!context) {
    throw new Error('useAnalysis must be used inside AnalysisProvider')
  }
  return context
}
