import { useState, useEffect } from 'react'
import { isTextField } from '../utils/textField'

/**
 * В Telegram WebView visualViewport часто не отражает клавиатуру — по фокусу на поле
 * считаем, что клавиатура может быть открыта, и прячем нижнюю навигацию.
 */
export default function useTextInputFocus() {
  const [active, setActive] = useState(false)

  useEffect(() => {
    const sync = () => {
      setActive(isTextField(document.activeElement))
    }

    const onFocusIn = (e) => {
      if (isTextField(e.target)) setActive(true)
    }
    const onFocusOut = () => {
      requestAnimationFrame(sync)
    }

    document.addEventListener('focusin', onFocusIn, true)
    document.addEventListener('focusout', onFocusOut, true)
    return () => {
      document.removeEventListener('focusin', onFocusIn, true)
      document.removeEventListener('focusout', onFocusOut, true)
    }
  }, [])

  return active
}
