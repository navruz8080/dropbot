import { useEffect, useRef } from 'react'
import { useMotionLab } from './lab'

/** Появление блоков меню и карусели. */
export default function LabStagger({ children, className, replay = '', step = 55, shift = 32, duration = 420 }) {
  const on = useMotionLab()
  const ref = useRef(null)

  useEffect(() => {
    if (!on || !ref.current) return undefined
    const rootEl = ref.current
    let dead = false
    let anim
    import('animejs').then(({ animate, stagger }) => {
      if (dead) return
      const nodes = rootEl.querySelectorAll('[data-lab]')
      if (!nodes.length) return
      anim = animate(nodes, {
        opacity: [0, 1],
        y: [shift, 0],
        scale: [0.94, 1],
        delay: stagger(step),
        duration,
        ease: 'outCubic',
      })
    })
    return () => {
      dead = true
      try { anim?.cancel() } catch (_) {}
    }
  }, [on, replay, step, shift, duration])

  return <div ref={ref} className={className}>{children}</div>
}
