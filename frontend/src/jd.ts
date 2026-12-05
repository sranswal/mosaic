// The recruiter's current JD, shared across screens and remembered per browser.
import { useCallback, useEffect, useState } from 'react'

const KEY = 'ccl.jd'
const JOB_KEY = 'ccl.job'
const listeners = new Set<(v: string) => void>()

export function readJD(): string {
  try { return localStorage.getItem(KEY) ?? '' } catch { return '' }
}

export function useJD(): [string, (v: string) => void] {
  const [jd, set] = useState(readJD)
  useEffect(() => { listeners.add(set); return () => { listeners.delete(set) } }, [])
  const update = useCallback((v: string) => {
    try { localStorage.setItem(KEY, v) } catch { /* private mode */ }
    listeners.forEach(l => l(v))
  }, [])
  return [jd, update]
}

export function readJob(): { job_id: string; title: string } | null {
  try { const v = localStorage.getItem(JOB_KEY); return v ? JSON.parse(v) : null } catch { return null }
}
export function writeJob(job: { job_id: string; title: string } | null) {
  try { job ? localStorage.setItem(JOB_KEY, JSON.stringify(job)) : localStorage.removeItem(JOB_KEY) } catch { /* private mode */ }
}

/** Forget the current job / JD / cached results — used by the logo to return to the starting dashboard. */
export function resetSession() {
  try { localStorage.removeItem(KEY); localStorage.removeItem(JOB_KEY); sessionStorage.removeItem('mosaic.results') } catch { /* private mode */ }
  listeners.forEach(l => l(''))
}
