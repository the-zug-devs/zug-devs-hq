import * as React from "react";

interface State {
  error: Error | null;
}

export default class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  State
> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  render() {
    if (this.state.error) {
      return (
        <div role="alert" className="rounded-xl border p-6">
          <h2 className="font-semibold">Something broke</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {this.state.error.message}
          </p>
          <button
            className="mt-4 text-sm underline"
            onClick={() => this.setState({ error: null })}
          >
            Try again
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
