// Light / dark preference: follows the OS until the user picks; remembered per browser.
import { useEffect, useState } from 'react'

type Theme = 'light' | 'dark' | 'system'
const KEY = 'mosaic.theme'

function apply(t: Theme) {
  const root = document.documentElement
  if (t === 'system') root.removeAttribute('data-theme'); else root.setAttribute('data-theme', t)
}

export function useTheme(): [Theme, (t: Theme) => void, boolean] {
  const [theme, set] = useState<Theme>(() => {
    const q = new URLSearchParams(window.location.search).get('theme')  // ?theme=light|dark for demos / screenshots
    if (q === 'light' || q === 'dark') return q
    try { return (localStorage.getItem(KEY) as Theme) || 'dark' } catch { return 'dark' }
  })
  useEffect(() => { apply(theme) }, [theme])
  const isDark = theme === 'dark' || (theme === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches)
  const update = (t: Theme) => { try { localStorage.setItem(KEY, t) } catch { /* private mode */ } set(t) }
  return [theme, update, isDark]
}
