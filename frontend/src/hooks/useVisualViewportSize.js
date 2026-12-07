import { useState, useEffect } from 'react'

/**
 * Размер видимой области (сужается при открытой клавиатуре в Telegram WebView).
 */
export default function useVisualViewportSize() {
  const [dims, setDims] = useState(() => {
    if (typeof window === 'undefined') return { width: 390, height: 700, offsetTop: 0 }
    const vv = window.visualViewport
    return {
      width: vv?.width ?? window.innerWidth,
      height: vv?.height ?? window.innerHeight,
      offsetTop: vv?.offsetTop ?? 0,
    }
  })

  useEffect(() => {
    const vv = window.visualViewport
    const update = () => {
      if (vv) {
        setDims({ width: vv.width, height: vv.height, offsetTop: vv.offsetTop || 0 })
      } else {
        setDims({ width: window.innerWidth, height: window.innerHeight, offsetTop: 0 })
      }
    }
    if (vv) {
      vv.addEventListener('resize', update)
      vv.addEventListener('scroll', update)
    }
    window.addEventListener('resize', update)
    update()
    return () => {
      if (vv) {
        vv.removeEventListener('resize', update)
        vv.removeEventListener('scroll', update)
      }
      window.removeEventListener('resize', update)
    }
  }, [])

  return dims
}
