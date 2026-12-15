import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAnalysis } from './useAnalysis'

export function useStartAnalysis() {
  const { analysis, analyze } = useAnalysis()
  const navigate = useNavigate()
  const [pending, setPending] = useState(false)

  const start = async () => {
    if (pending) return
    if (analysis) {
      navigate('/dashboard')
      return
    }

    setPending(true)
    try {
      await analyze()
      navigate('/dashboard')
    } catch {
      // Error state is rendered from the analysis context.
    } finally {
      setPending(false)
    }
  }

  return { start, pending }
}
