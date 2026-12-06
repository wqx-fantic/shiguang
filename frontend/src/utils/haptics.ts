export function haptic(kind: 'light' | 'success' = 'light') {
  if (typeof navigator === 'undefined' || typeof navigator.vibrate !== 'function') return
  if (typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    return
  }
  navigator.vibrate(kind === 'success' ? [8, 24, 8] : 10)
}
