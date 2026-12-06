/** iOS sheet / 边缘手势：动量投射、橡皮筋、松手落点。 */

export function project(velocityPxPerSec: number, decelerationRate = 0.998): number {
  return ((velocityPxPerSec / 1000) * decelerationRate) / (1 - decelerationRate)
}

export function rubberband(overshoot: number, dimension: number, constant = 0.55): number {
  if (dimension <= 0) return 0
  return (overshoot * dimension * constant) / (dimension + constant * Math.abs(overshoot))
}

export function velocityFromSamples(samples: Array<{ t: number; y: number }>): number {
  if (samples.length < 2) return 0
  const last = samples[samples.length - 1]
  const prev = samples[Math.max(0, samples.length - 4)]
  const dt = last.t - prev.t
  if (dt <= 0) return 0
  return ((last.y - prev.y) / dt) * 1000
}

export type SheetTarget = 'close' | 'expand' | 'collapse' | 'rest'

export function pickSheetTarget(opts: {
  offsetY: number
  velocityY: number
  expanded: boolean
  expandable: boolean
  dismissPx?: number
}): SheetTarget {
  const dismissPx = opts.dismissPx ?? 140
  const projected = opts.offsetY + project(opts.velocityY)
  if (opts.velocityY > 900 || projected > dismissPx) return 'close'
  if (opts.expandable && !opts.expanded && (opts.velocityY < -500 || projected < -64)) {
    return 'expand'
  }
  if (opts.expandable && opts.expanded && (opts.velocityY > 500 || projected > 64)) {
    return 'collapse'
  }
  return 'rest'
}

export function setSheetProgress(progress: number) {
  if (typeof document === 'undefined') return
  const p = Math.min(1, Math.max(0, progress))
  document.documentElement.style.setProperty('--sheet-progress', String(p))
}
