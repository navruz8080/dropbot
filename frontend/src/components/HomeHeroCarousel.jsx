import { useEffect, useRef, useState } from 'react'
import { useMotionLab } from '../motion/lab'

const DWELL_MS = 5200
const SLIDE_MS = 520

function prefersReducedMotion() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

export default function HomeHeroCarousel({ slides }) {
  const count = slides.length
  const loop = count > 1
  const [pos, setPos] = useState(0)
  const [anim, setAnim] = useState(true)
  const [drag, setDrag] = useState(0)
  const [paused, setPaused] = useState(false)
  const [hidden, setHidden] = useState(false)
  const posRef = useRef(0)
  const dragRef = useRef({ active: false, x: 0, dx: 0, locked: false })
  const reduced = useRef(prefersReducedMotion())
  const dotsRef = useRef(null)
  const lab = useMotionLab()

  posRef.current = pos
  const logical = pos >= count ? 0 : pos
  const stepNext = (p) => {
    const cur = p >= count ? 0 : p
    if (reduced.current) return (cur + 1) % count
    return cur + 1
  }

  useEffect(() => {
    if (posRef.current >= count) {
      setAnim(false)
      setPos(0)
    }
  }, [count])

  useEffect(() => {
    if (!lab || !dotsRef.current) return undefined
    let dead = false
    let anim
    import('animejs').then(({ animate, stagger }) => {
      if (dead || !dotsRef.current) return
      anim = animate(dotsRef.current.querySelectorAll('button'), {
        opacity: [0, 1],
        y: [14, 0],
        scale: [0.7, 1],
        delay: stagger(60),
        duration: 520,
        ease: 'outBack',
      })
    })
    return () => {
      dead = true
      try { anim?.cancel() } catch (_) {}
    }
  }, [lab, count])

  useEffect(() => {
    const onVis = () => setHidden(document.hidden)
    document.addEventListener('visibilitychange', onVis)
    return () => document.removeEventListener('visibilitychange', onVis)
  }, [])

  useEffect(() => {
    if (!loop || paused || hidden || reduced.current) return undefined
    const id = setTimeout(() => {
      setDrag(0)
      setAnim(true)
      setPos(stepNext)
    }, DWELL_MS)
    return () => clearTimeout(id)
  }, [pos, count, loop, paused, hidden])

  const settle = (event) => {
    if (event.target !== event.currentTarget) return
    if (event.propertyName !== 'transform') return
    if (posRef.current !== count) return
    setAnim(false)
    setPos(0)
    requestAnimationFrame(() => {
      requestAnimationFrame(() => setAnim(true))
    })
  }

  const goTo = (index) => {
    if (index === logical) return
    setDrag(0)
    if (posRef.current >= count) {
      setAnim(false)
      setPos(0)
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          setAnim(true)
          setPos(index)
        })
      })
      return
    }
    setAnim(true)
    setPos(index)
  }

  const goPrev = () => {
    if (posRef.current === 0) {
      setAnim(false)
      setPos(count)
      requestAnimationFrame(() => {
        requestAnimationFrame(() => {
          setAnim(true)
          setPos(count - 1)
        })
      })
      return
    }
    setAnim(true)
    setPos((p) => p - 1)
  }

  const onPointerDown = (event) => {
    if (!loop || event.button !== 0) return
    dragRef.current = { active: true, x: event.clientX, dx: 0, locked: false }
    setPaused(true)
  }

  const onPointerMove = (event) => {
    const dragState = dragRef.current
    if (!dragState.active) return
    const dx = event.clientX - dragState.x
    dragState.dx = dx
    if (!dragState.locked) {
      if (Math.abs(dx) < 10) return
      dragState.locked = true
      setAnim(false)
      event.currentTarget.setPointerCapture(event.pointerId)
    }
    setDrag(dx)
  }

  const onPointerUp = () => {
    const dragState = dragRef.current
    if (!dragState.active) return
    const dx = dragState.dx
    const locked = dragState.locked
    dragRef.current = { active: false, x: 0, dx: 0, locked: false }
    setDrag(0)
    setPaused(false)
    if (!locked) {
      setAnim(true)
      return
    }
    if (dx <= -48) {
      setAnim(true)
      setPos(stepNext)
      return
    }
    if (dx >= 48) {
      goPrev()
      return
    }
    setAnim(true)
  }

  const track = loop ? [...slides, slides[0]] : slides
  const shift = `calc(-${pos * 100}% + ${drag}px)`

  return (
    <div>
      <div
        className="overflow-hidden"
        style={{ touchAction: 'pan-y' }}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
      >
        <div
          className="flex w-full"
          onTransitionEnd={settle}
          style={{
            transform: `translate3d(${shift}, 0, 0)`,
            transition: anim && drag === 0 && !reduced.current
              ? `transform ${SLIDE_MS}ms cubic-bezier(0.22, 1, 0.36, 1)`
              : 'none',
          }}
        >
          {track.map((slide, i) => (
            <div
              key={`${slide.key}-${i}`}
              className="w-full shrink-0 grow-0 basis-full min-w-0"
              aria-hidden={i !== pos}
              inert={i !== pos ? true : undefined}
            >
              {slide.node}
            </div>
          ))}
        </div>
      </div>

      {loop && (
        <div ref={dotsRef} className="flex justify-center gap-1 mt-2">
          {slides.map((slide, i) => {
            const on = logical === i
            return (
              <button
                key={slide.key}
                type="button"
                aria-label={slide.label}
                aria-current={on ? 'true' : undefined}
                onClick={() => goTo(i)}
                className="h-11 px-1 flex items-center"
              >
                <span
                  className="relative block h-1.5 rounded-full overflow-hidden"
                  style={{
                    width: on ? 28 : 8,
                    background: 'var(--border)',
                    transition: reduced.current ? 'none' : 'width 280ms ease',
                  }}
                >
                  {on && !reduced.current && !paused && !hidden && (
                    <span
                      key={pos}
                      className="hero-progress absolute inset-y-0 left-0 w-full rounded-full"
                      style={{ background: 'var(--brand-blue)', animationDuration: `${DWELL_MS}ms` }}
                    />
                  )}
                  {on && (reduced.current || paused || hidden) && (
                    <span className="absolute inset-0 rounded-full" style={{ background: 'var(--brand-blue)' }} />
                  )}
                </span>
              </button>
            )
          })}
        </div>
      )}
    </div>
  )
}
