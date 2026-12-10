// Catches render errors: reports them and shows a fallback instead of a blank page.
// React has no hook for this, so an error boundary has to be a class component.

import { Component, type ErrorInfo, type ReactNode } from "react";
import { ApiErrorDetails } from "@/api/api-error-details.tsx";
import { ApiError } from "@/api/client.ts";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert.tsx";

type Props = Readonly<{
  onError: (error: Error, componentStack: string | undefined) => void;
  children: ReactNode;
}>;
type State = Readonly<{ error: Error | undefined }>;

export class ErrorBoundary extends Component<Props, State> {
  override state: State = { error: undefined };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  override componentDidCatch(error: Error, info: ErrorInfo): void {
    this.props.onError(error, info.componentStack ?? undefined);
  }

  override render(): ReactNode {
    const { error } = this.state;
    if (error === undefined) {
      return this.props.children;
    }
    return (
      <Alert variant="destructive" className="m-6 max-w-xl">
        <AlertTitle>Something went wrong</AlertTitle>
        <AlertDescription>
          {error instanceof ApiError && error.requestId !== undefined ? (
            <ApiErrorDetails error={error} />
          ) : (
            <p>The error was reported. Reload the page to continue.</p>
          )}
        </AlertDescription>
      </Alert>
    );
  }
}
