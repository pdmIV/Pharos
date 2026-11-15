import { useLayoutEffect, useState } from 'react'

export const DEFAULT_HUE = 215
export const DEFAULT_OPACITY = 62
export const DEFAULT_THEME = 'dark'

function savedNumber(key: string, fallback: number, min: number, max: number) {
  try {
    const raw = localStorage.getItem(key)
    const value = raw === null || !raw.trim() ? NaN : Number(raw)
    return Number.isFinite(value) ? Math.round(Math.min(max, Math.max(min, value))) : fallback
  } catch { return fallback }
}

export function useAppearance() {
  const [dark, setDark] = useState(() => { try { return (localStorage.getItem('theme') || DEFAULT_THEME) !== 'light' } catch { return true } })
  const [hue, setHue] = useState(() => savedNumber('glass-hue', DEFAULT_HUE, 0, 360))
  const [opacity, setOpacity] = useState(() => savedNumber('glass-opacity', DEFAULT_OPACITY, 20, 100))

  useLayoutEffect(() => {
    const root = document.documentElement
    root.dataset.theme = dark ? 'dark' : 'light'
    root.style.setProperty('--tint-hue', String(hue))
    root.style.setProperty('--glass-opacity', String(opacity / 100))
    try {
      localStorage.setItem('theme', dark ? 'dark' : 'light')
      localStorage.setItem('glass-hue', String(hue))
      localStorage.setItem('glass-opacity', String(opacity))
    } catch { /* Appearance still works when browser storage is unavailable. */ }
  }, [dark, hue, opacity])

  return { dark, setDark, hue, setHue, opacity, setOpacity, reset: () => { setHue(DEFAULT_HUE); setOpacity(DEFAULT_OPACITY) } }
}
