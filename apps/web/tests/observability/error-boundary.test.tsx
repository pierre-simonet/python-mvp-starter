import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, type MockInstance, vi } from "vitest";
import { ApiError } from "../../src/api/client.ts";
import { ErrorBoundary } from "../../src/observability/error-boundary.tsx";

function Throws({ error }: Readonly<{ error: Error }>): never {
  throw error;
}

describe("ErrorBoundary", () => {
  // React logs the caught error itself: keep the test output readable.
  let consoleError: MockInstance;
  beforeEach(() => {
    consoleError = vi.spyOn(console, "error").mockImplementation(() => undefined);
  });
  afterEach(() => {
    consoleError.mockRestore();
  });

  it("reports a render error with its component stack and shows a fallback", () => {
    const reported: { message: string; componentStack: string | undefined }[] = [];

    render(
      <ErrorBoundary
        onError={(error, componentStack) =>
          reported.push({ message: error.message, componentStack })
        }
      >
        <Throws error={new Error("render failed")} />
      </ErrorBoundary>,
    );

    expect(screen.getByText("Something went wrong")).toBeInTheDocument();
    expect(
      screen.getByText("The error was reported. Reload the page to continue."),
    ).toBeInTheDocument();
    expect(reported).toEqual([
      { message: "render failed", componentStack: expect.stringContaining("Throws") },
    ]);
  });

  it("shows the reference of an API error thrown during render", () => {
    render(
      <ErrorBoundary onError={() => undefined}>
        <Throws error={new ApiError(500, "Internal error", undefined, "req-42")} />
      </ErrorBoundary>,
    );

    expect(screen.getByText("Reference: req-42")).toBeInTheDocument();
  });

  it("renders its children when nothing fails", () => {
    render(
      <ErrorBoundary onError={() => undefined}>
        <p>All good</p>
      </ErrorBoundary>,
    );

    expect(screen.getByText("All good")).toBeInTheDocument();
  });
});
