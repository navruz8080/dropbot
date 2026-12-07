import { useState, useEffect } from 'react'
import { isTextFieldFocused } from '../utils/textField'

/**
 * Высота клавиатуры: visualViewport + разница Telegram WebApp (viewportStableHeight − viewportHeight).
 * Во многих WebView innerHeight − vv.height даёт 0, а TG API — нет.
 *
 * Замер разрешён только при фокусе в текстовом поле. Иначе свайп по мини-аппу
 * читался как открытие клавиатуры: Telegram меняет viewportHeight, пока апп
 * разворачивают пальцем, и нижний бар на мгновение исчезал.
 */

/** Ниже этого порога прирост даёт не клавиатура, а панели WebView и оттяг при свайпе. */
const MIN_PLAUSIBLE_KEYBOARD_PX = 90

function computeKeyboardHeight() {
  if (!isTextFieldFocused()) return 0

  let h = 0
  const vv = window.visualViewport
  if (vv) {
    h = Math.max(h, Math.max(0, window.innerHeight - vv.height - (vv.offsetTop || 0)))
  }
  const tg = window.Telegram?.WebApp
  if (tg && typeof tg.viewportStableHeight === 'number' && typeof tg.viewportHeight === 'number') {
    const d = tg.viewportStableHeight - tg.viewportHeight
    if (d > 0) h = Math.max(h, d)
  }
  return h < MIN_PLAUSIBLE_KEYBOARD_PX ? 0 : h
}

export default function useKeyboard() {
  const [keyboardHeight, setKeyboardHeight] = useState(0)

  useEffect(() => {
    const update = () => setKeyboardHeight(computeKeyboardHeight())

    const vv = window.visualViewport
    vv?.addEventListener('resize', update)
    vv?.addEventListener('scroll', update)

    const tg = window.Telegram?.WebApp
    const onViewport = () => update()
    tg?.onEvent?.('viewportChanged', onViewport)

    window.addEventListener('resize', update)
    /* Замер зависит от фокуса — без этого высота осталась бы прежней до следующего
       события вьюпорта, и отступ под клавиатуру висел бы после ухода из поля.
       На focusout ждём кадр: activeElement там ещё не переехал на новое поле,
       иначе при переходе между полями отступ моргал бы нулём. */
    const updateAfterFrame = () => requestAnimationFrame(update)
    document.addEventListener('focusin', update, true)
    document.addEventListener('focusout', updateAfterFrame, true)
    update()

    return () => {
      vv?.removeEventListener('resize', update)
      vv?.removeEventListener('scroll', update)
      try {
        tg?.offEvent?.('viewportChanged', onViewport)
      } catch (_) {}
      window.removeEventListener('resize', update)
      document.removeEventListener('focusin', update, true)
      document.removeEventListener('focusout', updateAfterFrame, true)
    }
  }, [])

  return keyboardHeight
}
