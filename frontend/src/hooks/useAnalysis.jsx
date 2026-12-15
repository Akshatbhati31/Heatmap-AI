import { createContext, useCallback, useContext, useRef, useState } from 'react'
import { analyzeCity, toApiErrorMessage } from '../services/api'
import { buildAnalyzeRequest, isStaleIdentity } from '../utils/liveAnalysis'

const AnalysisContext = createContext(null)

const DEFAULT_CITY = 'Demo City'
const STORAGE_KEY = 'heatmap-ai:last-analysis:v1'

function readRestored() {
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw)
    if (!parsed?.analysis || !Array.isArray(parsed.analysis.zones)) return null
    return {
      analysis: parsed.analysis,
      mode: parsed.mode === 'live' ? 'live' : 'demo',
      city:
        typeof parsed.city === 'string' && parsed.city
          ? parsed.city
          : (parsed.analysis.city ?? DEFAULT_CITY),
    }
  } catch {
    return null
  }
}

export function AnalysisProvider({ children }) {
  const [restoredInitial] = useState(readRestored)
  const [analysis, setAnalysis] = useState(restoredInitial?.analysis ?? null)
  const [status, setStatus] = useState(restoredInitial ? 'ready' : 'idle')
  const [error, setError] = useState(null)
  const [mode, setMode] = useState(restoredInitial?.mode ?? 'demo')
  const [city, setCity] = useState(restoredInitial?.city ?? DEFAULT_CITY)
  const [restored, setRestored] = useState(Boolean(restoredInitial))

  const modeRef = useRef(restoredInitial?.mode ?? 'demo')
  const cityRef = useRef(restoredInitial?.city ?? DEFAULT_CITY)
  const analysisRef = useRef(restoredInitial?.analysis ?? null)
  const seqRef = useRef(0)
  const controllerRef = useRef(null)

  const analyze = useCallback(async (options = {}) => {
    let req
    try {
      req = buildAnalyzeRequest({
        mode: options.mode ?? modeRef.current,
        city: options.city ?? cityRef.current,
      })
    } catch (builderError) {
      setError(builderError.message)
      setStatus(analysisRef.current ? 'ready' : 'error')
      throw builderError
    }

    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    const identity = ++seqRef.current
    setStatus('loading')
    setError(null)

    try {
      const data = await analyzeCity({
        city: req.city,
        dataMode: req.data_mode,
        signal: controller.signal,
      })
      if (isStaleIdentity(identity, seqRef.current)) return data

      analysisRef.current = data
      modeRef.current = req.data_mode
      cityRef.current = req.city
      setAnalysis(data)
      setMode(req.data_mode)
      setCity(req.city)
      setRestored(false)
      try {
        window.sessionStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            analysis: data,
            mode: req.data_mode,
            city: req.city,
            savedAt: new Date().toISOString(),
          }),
        )
      } catch {
        // Retention is best-effort; analysis still succeeds without it.
      }
      setStatus('ready')
      return data
    } catch (requestError) {
      if (isStaleIdentity(identity, seqRef.current)) throw requestError
      const aborted =
        controller.signal.aborted ||
        requestError?.code === 'ERR_CANCELED' ||
        requestError?.name === 'AbortError' ||
        requestError?.name === 'CanceledError'
      if (aborted) {
        setStatus(analysisRef.current ? 'ready' : 'idle')
        setError(null)
        throw requestError
      }
      setError(toApiErrorMessage(requestError))
      setStatus(analysisRef.current ? 'ready' : 'error')
      throw requestError
    } finally {
      if (!isStaleIdentity(identity, seqRef.current)) {
        controllerRef.current = null
      }
    }
  }, [])

  const cancelAnalysis = useCallback(() => {
    controllerRef.current?.abort()
    seqRef.current += 1
    controllerRef.current = null
    setError(null)
    setStatus(analysisRef.current ? 'ready' : 'idle')
  }, [])

  const ensureAnalysis = useCallback(() => {
    if (analysisRef.current) return Promise.resolve(analysisRef.current)
    return analyze().catch(() => null)
  }, [analyze])

  const refresh = useCallback(
    () =>
      analyze({
        mode: analysisRef.current?.data_mode ?? modeRef.current,
        city: analysisRef.current?.city ?? cityRef.current,
      }).catch(() => null),
    [analyze],
  )

  const setSelection = useCallback((selection) => {
    const req = buildAnalyzeRequest(selection)
    modeRef.current = req.data_mode
    cityRef.current = req.city
    setMode(req.data_mode)
    setCity(req.city)
    setRestored(false)
    return req
  }, [])

  const value = {
    analysis,
    status,
    error,
    city: cityRef.current && analysis ? analysis.city : city,
    mode: analysis?.data_mode ?? mode,
    selection: {
      mode: analysis?.data_mode ?? mode,
      city: analysis?.city ?? city,
    },
    restored,
    analyze,
    ensureAnalysis,
    refresh,
    cancelAnalysis,
    setSelection,
    clearError: () => setError(null),
  }

  return <AnalysisContext.Provider value={value}>{children}</AnalysisContext.Provider>
}

export function useAnalysis() {
  const context = useContext(AnalysisContext)
  if (!context) {
    throw new Error('useAnalysis must be used within AnalysisProvider')
  }
  return context
}
