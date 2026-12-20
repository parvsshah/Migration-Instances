import { useState, useEffect, useCallback } from 'react'
import { getResults } from '../services/lambdaService.js'

const POLL_INTERVAL_MS = 3000

export function useAnalysis(jobId) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(Boolean(jobId))
  const [error, setError] = useState(null)

  const fetch = useCallback(async () => {
    if (!jobId) return
    setLoading(true); setError(null)
    try { const result = await getResults(jobId); setData(result); return result }
    catch (err) { setError(err.message); throw err }
    finally { setLoading(false) }
  }, [jobId])

  useEffect(() => {
    let cancelled = false
    let timer
    async function poll() {
      try {
        const result = await getResults(jobId)
        if (cancelled) return
        setData(result); setError(null)
        if (result?.status === 'queued' || result?.status === 'analyzing') timer = window.setTimeout(poll, POLL_INTERVAL_MS)
      } catch (err) { if (!cancelled) setError(err.message) }
      finally { if (!cancelled) setLoading(false) }
    }
    if (jobId) poll()
    return () => { cancelled = true; if (timer) window.clearTimeout(timer) }
  }, [jobId])

  return { data, loading, error, refetch: fetch }
}
