import { useCallback, useEffect, useState } from 'react'

const STORAGE_KEY = 'heatmap-ai:shortlist:v1'

function readShortlist(key = STORAGE_KEY) {
  try {
    const raw = window.localStorage.getItem(key)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed.filter((item) => typeof item === 'string') : []
  } catch {
    return []
  }
}

export function useShortlist(namespace = 'default') {
  const storageKey = `${STORAGE_KEY}:${namespace}`
  const [ids, setIds] = useState(() => readShortlist(storageKey))

  useEffect(() => {
    setIds(readShortlist(storageKey))
    // Reload when the analysis context (mode/city/analysis) changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [namespace])

  useEffect(() => {
    try {
      window.localStorage.setItem(storageKey, JSON.stringify(ids))
    } catch {
      // Storage may be blocked; the shortlist still works in memory.
    }
  }, [ids, storageKey])

  const toggle = useCallback((id) => {
    setIds((current) =>
      current.includes(id) ? current.filter((item) => item !== id) : [...current, id],
    )
  }, [])

  const clear = useCallback(() => setIds([]), [])
  const has = useCallback((id) => ids.includes(id), [ids])

  return { ids, toggle, has, clear }
}
