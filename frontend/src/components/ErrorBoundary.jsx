import { Component } from 'react'

export default class ErrorBoundary extends Component {
  state = { error: null }

  static getDerivedStateFromError(error) {
    return { error }
  }

  render() {
    if (this.state.error) {
      return (
        <div
          className="min-h-screen p-6 flex flex-col items-center justify-center text-center"
          style={{ background: 'var(--tg-bg, #1a1a2e)', color: 'var(--tg-text, #fff)' }}
        >
          <p className="text-sm font-semibold mb-2">Ошибка загрузки</p>
          <p className="text-xs opacity-80 break-all max-w-md">{String(this.state.error?.message || this.state.error)}</p>
          <button
            type="button"
            className="mt-4 px-4 py-2 rounded-xl text-sm font-medium"
            style={{ background: 'var(--brand-blue, #2B5CE6)', color: '#fff' }}
            onClick={() => window.location.reload()}
          >
            Обновить
          </button>
        </div>
      )
    }
    return this.props.children
  }
}
