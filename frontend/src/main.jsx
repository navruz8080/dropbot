import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.jsx'
import KeyboardInsetProvider from './components/KeyboardInsetProvider.jsx'
import ErrorBoundary from './components/ErrorBoundary.jsx'
import { ToastProvider } from './components/ToastProvider.jsx'
import { ThemeProvider } from './components/ThemeProvider.jsx'
import { applyStoredTheme } from './lib/theme'
import { applySafeInsets } from './lib/telegramSafeArea'
import { LanguageProvider } from './i18n/LanguageContext.jsx'

// Инициализируем Telegram WebApp как можно раньше
const tg = window.Telegram?.WebApp
if (tg) {
  tg.ready()
  tg.expand()
  // Отключаем вертикальный свайп-закрытие на iOS
  if (tg.disableVerticalSwipes) tg.disableVerticalSwipes()
}

// Тему и верхний отступ — до первого кадра, иначе мелькнет чужое оформление
// или карточка наедет на кнопки Telegram в fullscreen.
applyStoredTheme()
applySafeInsets()

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <ErrorBoundary>
      <LanguageProvider>
        <ThemeProvider>
          <ToastProvider>
            <KeyboardInsetProvider>
              <App />
            </KeyboardInsetProvider>
          </ToastProvider>
        </ThemeProvider>
      </LanguageProvider>
    </ErrorBoundary>
  </StrictMode>,
)
