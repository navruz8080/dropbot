/**
 * Подстройка поля под клавиатуру: если нижний край уже в видимой зоне — не трогаем DOM.
 */
const DEFAULT_MARGIN = 8

export function getVisibleAreaBottom() {
  const vv = window.visualViewport
  if (!vv) return window.innerHeight
  return vv.offsetTop + vv.height
}

export function scrollInputIntoViewIfNeeded(el, options = {}) {
  const margin = options.margin ?? DEFAULT_MARGIN
  if (!el || typeof el.getBoundingClientRect !== 'function') return

  const vv = window.visualViewport
  if (!vv) {
    el.scrollIntoView({ block: 'nearest', inline: 'nearest' })
    return
  }

  const rect = el.getBoundingClientRect()
  const visibleBottom = vv.offsetTop + vv.height

  if (rect.bottom <= visibleBottom - margin) {
    return
  }

  el.scrollIntoView({ block: 'nearest', inline: 'nearest' })
}

/** Один rAF + одна отложенная попытка после анимации клавиатуры. */
export function scheduleScrollInputIntoView(el) {
  const run = () => scrollInputIntoViewIfNeeded(el)
  requestAnimationFrame(() => {
    requestAnimationFrame(run)
  })
  setTimeout(run, 220)
}
