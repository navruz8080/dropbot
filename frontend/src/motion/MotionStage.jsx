import { useEffect, useState } from 'react'
import { Routes, useLocation } from 'react-router-dom'
import { useMotionLab } from './lab'

const EASE = [0.22, 1, 0.36, 1]

export default function MotionStage({ children }) {
  const on = useMotionLab()
  const location = useLocation()
  const [motion, setMotion] = useState(null)

  useEffect(() => {
    if (!on) return undefined
    let live = true
    import('motion/react').then((mod) => {
      if (live) setMotion(() => mod.motion)
    })
    return () => { live = false }
  }, [on])

  if (!on || !motion) return <Routes>{children}</Routes>
  const Stage = motion.div
  return (
    <Stage
      key={location.pathname}
      initial={{ opacity: 0, y: 42 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.62, ease: EASE }}
    >
      <Routes location={location}>{children}</Routes>
    </Stage>
  )
}
