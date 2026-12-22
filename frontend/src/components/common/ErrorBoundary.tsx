import { Component, type ErrorInfo, type ReactNode } from "react";
import { ErrorState } from "@/components/common/StateBlocks";

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    message: "",
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message || "Unexpected rendering error" };
  }

  public componentDidCatch(_error: Error, _errorInfo: ErrorInfo) {
    // Intentionally omit raw error internals from client logs in production.
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div className="mx-auto max-w-2xl p-6">
          <ErrorState
            title="Something went wrong"
            message={this.state.message}
            onRetry={() => this.setState({ hasError: false, message: "" })}
          />
        </div>
      );
    }
    return this.props.children;
  }
}
