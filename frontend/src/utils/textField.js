/**
 * Поля, при фокусе в которых WebView поднимает клавиатуру.
 * Общее место для хуков: раньше список типов дублировался и мог разойтись.
 */
const NON_TEXT_INPUT_TYPES = ['button', 'submit', 'checkbox', 'radio', 'hidden', 'file', 'image']

export function isTextField(el) {
  if (!el?.matches) return false
  if (el.matches('textarea')) return true
  if (el.matches('select')) return true
  if (!el.matches('input')) return false
  const type = (el.type || 'text').toLowerCase()
  return !NON_TEXT_INPUT_TYPES.includes(type)
}

export function isTextFieldFocused() {
  return isTextField(document.activeElement)
}
