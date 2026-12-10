// What an error alert shows: the API's detail when there is one, and the request ID as a
// reference, so a screenshot is enough to find the matching lines in the API logs.

import type { ReactNode } from "react";
import { ApiError } from "./client.ts";

export function ApiErrorDetails({ error }: Readonly<{ error: Error }>): ReactNode {
  if (!(error instanceof ApiError)) {
    return <p>An unexpected error occurred.</p>;
  }
  return (
    <>
      <p>{error.detail ?? error.message}</p>
      {error.requestId === undefined ? null : (
        <span className="mt-1 block text-xs opacity-80">Reference: {error.requestId}</span>
      )}
    </>
  );
}
