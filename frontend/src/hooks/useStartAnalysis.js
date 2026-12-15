import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAnalysis } from './useAnalysis'
import { buildAnalyzeRequest } from '../utils/liveAnalysis'

export function useStartAnalysis() {
  const { analysis, analyze, mode, city } = useAnalysis()
  const navigate = useNavigate()
  const [pending, setPending] = useState(false)

  const start = async (selection) => {
    if (pending) return
    // Builder errors (invalid mode/city) propagate so callers can show them inline.
    const req = buildAnalyzeRequest(selection ?? { mode, city })
    if (
      analysis &&
      analysis.data_mode === req.data_mode &&
      analysis.city === req.city
    ) {
      navigate('/dashboard')
      return
    }
    setPending(true)
    try {
      await analyze({ mode: req.data_mode, city: req.city })
      navigate('/dashboard')
    } catch {
      // The analysis context error state is rendered by the destination page.
    } finally {
      setPending(false)
    }
  }

  return { start, pending }
}
