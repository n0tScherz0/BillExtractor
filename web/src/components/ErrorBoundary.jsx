import { Component } from 'react'
import { AlertCircle, RefreshCw } from 'lucide-react'

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false, message: '' }
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || 'Unexpected error occurred.' }
  }

  componentDidCatch(error, info) {
    console.error('Bill Studio UI error:', error, info)
  }

  render() {
    if (!this.state.hasError) return this.props.children
    return (
      <div
        className="flex min-h-screen items-center justify-center p-6"
        style={{ background: 'var(--bg-canvas)', color: 'var(--ink-primary)' }}
      >
        <div className="surface-card w-full max-w-md rounded-[28px] p-8 text-center">
          <div
            className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl"
            style={{ background: 'var(--danger-soft)', color: 'var(--danger)' }}
          >
            <AlertCircle className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-semibold tracking-tight">Something went wrong</h1>
          <p className="mt-2 text-[13.5px]" style={{ color: 'var(--ink-secondary)' }}>
            {this.state.message}
          </p>
          <p className="mt-1 text-[12px]" style={{ color: 'var(--ink-tertiary)' }}>
            Your saved bills and Excel files are safe on disk.
          </p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="mt-6 inline-flex cursor-pointer items-center gap-1.5 rounded-full px-5 py-2.5 text-[13.5px] font-medium text-white"
            style={{ background: 'var(--accent)' }}
          >
            <RefreshCw className="h-4 w-4" />
            Reload Bill Studio
          </button>
        </div>
      </div>
    )
  }
}
