// Turns a browser error into a report for the API logs. Errors the API answered with a request ID
// are not reported again: the API already logged them, under the reference the user sees.

import { type ApiClient, ApiError } from "@/api/client.ts";
import type { ClientErrorReport } from "@/api/generated/contracts.ts";

// The bounds of ClientErrorReportSchema (the API's schema): a report cut to these lengths is
// always accepted. A test checks that a report built from oversized input passes the schema.
const CLIENT_ERROR_MESSAGE_MAX_LENGTH = 1000;
const CLIENT_ERROR_PATH_MAX_LENGTH = 300;
const CLIENT_ERROR_STACK_MAX_LENGTH = 5000;

type Source = ClientErrorReport["source"];

/** At most this many reports per page load, each distinct error once: a loop can't flood the API. */
const MAX_REPORTS_PER_PAGE = 10;

export function isReportable(error: unknown): boolean {
  // An ApiError without a request ID came from something in front of the API (a proxy, a 502).
  return !(error instanceof ApiError && error.requestId !== undefined);
}

export function toReport(
  error: unknown,
  source: Source,
  path: string,
  componentStack?: string,
): ClientErrorReport {
  const message = (error instanceof Error ? error.message : String(error)).trim();
  const base = {
    source,
    message: (message === "" ? "Unknown error" : message).slice(0, CLIENT_ERROR_MESSAGE_MAX_LENGTH),
    path: (path.split(/[?#]/)[0] || "/").slice(0, CLIENT_ERROR_PATH_MAX_LENGTH),
  };
  const stack = [
    error instanceof Error ? error.stack : undefined,
    componentStack === undefined ? undefined : `Component stack:${componentStack}`,
  ]
    .filter((part) => part !== undefined)
    .join("\n\n");
  return stack === "" ? base : { ...base, stack: stack.slice(0, CLIENT_ERROR_STACK_MAX_LENGTH) };
}

export type ErrorReporter = (error: unknown, source: Source, componentStack?: string) => void;

/** Fire and forget: reporting must never throw, nor report its own failure (no loop). */
export function createErrorReporter(api: ApiClient, currentPath: () => string): ErrorReporter {
  const sent = new Set<string>();
  return (error, source, componentStack) => {
    if (!isReportable(error)) {
      return;
    }
    const report = toReport(error, source, currentPath(), componentStack);
    const key = `${report.source}:${report.message}`;
    if (sent.has(key) || sent.size >= MAX_REPORTS_PER_PAGE) {
      return;
    }
    sent.add(key);
    api.reportError(report).catch((failure: unknown) => {
      console.error("Could not report an error to the API", failure);
    });
  };
}
