import { Component, type ErrorInfo, type ReactNode } from 'react';

interface ErrorBoundaryProps {
  children: ReactNode;
  fallback?: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo): void {
    if (import.meta.env.DEV) {
      console.error('Unhandled UI error:', error, info);
    }
  }

  private handleReload = () => {
    window.location.reload();
  };

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        this.props.fallback ?? (
          <div className="turnstile-gate-page" role="alert">
            <div className="turnstile-gate-card">
              <h1 className="turnstile-gate-title">Đã xảy ra lỗi hiển thị</h1>
              <p className="turnstile-gate-desc">
                Một thành phần giao diện gặp sự cố hoặc vừa được cập nhật. Vui lòng tải lại trang.
              </p>
              <button type="button" className="btn btn-primary" onClick={this.handleReload}>
                Tải lại trang
              </button>
            </div>
          </div>
        )
      );
    }
    return this.props.children;
  }
}
