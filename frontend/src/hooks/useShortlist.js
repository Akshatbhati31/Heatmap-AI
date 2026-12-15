import { useCallback, useEffect, useState } from 'react'

const STORAGE_KEY = 'heatmap-ai:shortlist:v1'

function readShortlist() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed.filter((item) => typeof item === 'string') : []
  } catch {
    return []
  }
}

export function useShortlist() {
  const [ids, setIds] = useState(readShortlist)

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(ids))
    } catch {
      // Storage may be blocked; the shortlist still works in memory.
    }
  }, [ids])

  const toggle = useCallback((id) => {
    setIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    )
  }, [])

  const clear = useCallback(() => setIds([]), [])
  const has = useCallback((id) => ids.includes(id), [ids])

  return { ids, toggle, has, clear }
}
