import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { DropGame } from '../game/engine'
import { ACHIEVEMENTS } from '../game/achievements'
import { useT } from '../i18n/LanguageContext'
import './Game.css'

function bindHold(input, key, extra) {
  return {
    onPointerDown: (e) => {
      e.preventDefault()
      e.currentTarget.setPointerCapture(e.pointerId)
      e.currentTarget.classList.add('is-down')
      input.current[key] = true
      extra?.(true)
    },
    onPointerUp: (e) => {
      e.currentTarget.classList.remove('is-down')
      input.current[key] = false
      extra?.(false)
    },
    onPointerCancel: (e) => {
      e.currentTarget.classList.remove('is-down')
      input.current[key] = false
    },
  }
}

export default function Game() {
  const navigate = useNavigate()
  const { t } = useT()
  const canvasRef = useRef(null)
  const inputRef = useRef({
    left: false, right: false, up: false, down: false, bombOnce: false,
  })
  const [ui, setUi] = useState({ status: 'ready', packages: 0 })

  useEffect(() => {
    const prevOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const game = new DropGame(canvasRef.current, inputRef.current)
    game.onUi = setUi
    setUi(game.ui)
    game.start()

    const onKey = (e, down) => {
      const inp = inputRef.current
      if (['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown', ' '].includes(e.key)) e.preventDefault()
      if (e.repeat && (e.key === ' ' || e.key === 'z' || e.key === 'Z')) return
      if (e.key === 'ArrowLeft' || e.key === 'a' || e.key === 'A') inp.left = down
      if (e.key === 'ArrowRight' || e.key === 'd' || e.key === 'D') inp.right = down
      if (e.key === 'ArrowUp' || e.key === 'w' || e.key === 'W') inp.up = down
      if (e.key === 'ArrowDown' || e.key === 's' || e.key === 'S') inp.down = down
      if (down && (e.key === ' ' || e.key === 'z' || e.key === 'Z' || e.key === 'k' || e.key === 'K')) {
        inp.bombOnce = true
      }
    }
    const kd = (e) => onKey(e, true)
    const ku = (e) => onKey(e, false)
    window.addEventListener('keydown', kd)
    window.addEventListener('keyup', ku)
    return () => {
      document.body.style.overflow = prevOverflow
      game.stop()
      window.removeEventListener('keydown', kd)
      window.removeEventListener('keyup', ku)
    }
  }, [])

  const overlay = ui.status === 'ready'
    ? { title: t('game_title'), sub: t('game_start') }
    : ui.status === 'dead'
      ? { title: t('game_dead'), sub: t('game_again') }
      : ui.status === 'win'
        ? { title: t('game_win'), sub: t('game_again') }
        : null

  const fmt = (sec) => {
    const s = Math.max(0, Math.floor(sec || 0))
    return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
  }
  const res = ui.result
  const fresh = res?.fresh || []

  return (
    <div className="game-page" onContextMenu={(e) => e.preventDefault()}>
      <div className="game-hud">
        <button type="button" className="game-back" onClick={() => navigate('/')}>
          ← {t('game_back')}
        </button>
        <div className="game-hud-stats">
          <span className="game-chip">📦 {ui.packages ?? 0}/{ui.pkgTotal ?? 0}</span>
          <span className="game-chip">💣 {ui.bombs ?? 1}</span>
          <span className="game-chip">✦ {ui.range ?? 2}</span>
          {ui.exitOpen && <span className="game-chip">🏁 {t('game_goal')}</span>}
        </div>
      </div>

      <div className="game-stage">
        <canvas ref={canvasRef} />
        {overlay && (
          <div className="game-overlay">
            <h2>{overlay.title}</h2>
            {ui.status === 'win' && res && (
              <>
                <div className="game-stars">
                  {'★'.repeat(res.stars)}{'☆'.repeat(Math.max(0, 3 - res.stars))}
                </div>
                <p>📦 {ui.packages}/{ui.pkgTotal} · {t('game_score', { n: res.score })}</p>
                <p>{t('game_time_lbl', { t: fmt(ui.runTime) })}</p>
                {fresh.length > 0 && (
                  <div className="game-ach-row">
                    {fresh.map((id) => {
                      const meta = ACHIEVEMENTS.find((a) => a.id === id)
                      return (
                        <span key={id} className="game-ach">
                          {meta?.icon} {t(`ach_${id}`)}
                        </span>
                      )
                    })}
                  </div>
                )}
              </>
            )}
            <p>{overlay.sub}</p>
          </div>
        )}
      </div>

      <div className="game-pad">
        <div className="game-dpad">
          <button type="button" className="game-btn game-btn-dir game-btn-up" aria-label={t('game_up')} {...bindHold(inputRef, 'up')}>▲</button>
          <button type="button" className="game-btn game-btn-dir game-btn-left" aria-label={t('game_left')} {...bindHold(inputRef, 'left')}>◀</button>
          <button type="button" className="game-btn game-btn-dir game-btn-right" aria-label={t('game_right')} {...bindHold(inputRef, 'right')}>▶</button>
          <button type="button" className="game-btn game-btn-dir game-btn-down" aria-label={t('game_down')} {...bindHold(inputRef, 'down')}>▼</button>
        </div>
        <button
          type="button"
          className="game-btn game-btn-bomb"
          aria-label={t('game_bomb')}
          {...bindHold(inputRef, 'bomb', (down) => {
            if (down) inputRef.current.bombOnce = true
          })}
        >
          {t('game_bomb')}
        </button>
      </div>
    </div>
  )
}
