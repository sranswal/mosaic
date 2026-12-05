import { Component, type ReactNode } from 'react'

export default class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null }
  static getDerivedStateFromError(error: Error) { return { error } }
  render() {
    if (this.state.error) return <div className="page err"><h3>Something broke while rendering</h3><pre>{String(this.state.error.stack || this.state.error)}</pre></div>
    return this.props.children
  }
}
