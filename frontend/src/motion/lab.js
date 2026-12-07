import { useEffect, useState } from 'react'

const listeners = new Set()
let current = false
let started = false

export function motionLabOn() {
  if (typeof window === 'undefined') return false
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return false
  return true
}

function publish() {
  current = motionLabOn()
  const root = document.documentElement
  if (current) root.dataset.motionLab = '1'
  else delete root.dataset.motionLab
  listeners.forEach((fn) => fn(current))
}

function ensure() {
  if (started || typeof window === 'undefined') return
  started = true
  publish()
  const media = window.matchMedia('(prefers-reduced-motion: reduce)')
  const onChange = () => publish()
  if (media.addEventListener) media.addEventListener('change', onChange)
  else if (media.addListener) media.addListener(onChange)
}

export function useMotionLab() {
  const [on, setOn] = useState(current)
  useEffect(() => {
    ensure()
    listeners.add(setOn)
    setOn(current)
    return () => listeners.delete(setOn)
  }, [])
  return on
}
