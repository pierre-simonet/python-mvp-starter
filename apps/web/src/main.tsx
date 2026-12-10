import "./index.css";

import { MutationCache, QueryCache, QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ApiProvider } from "@/api/api-context.tsx";
import { httpApiClient } from "@/api/client.ts";
import { ErrorBoundary } from "@/observability/error-boundary.tsx";
import { createErrorReporter } from "@/observability/report-error.ts";
import { App } from "./app.tsx";

const root = document.getElementById("root");
if (root === null) {
  throw new Error("Element #root not found in index.html.");
}

const api = httpApiClient();
const report = createErrorReporter(api, () => window.location.pathname);

// Errors nobody caught, whatever their origin, end up in the API logs.
window.addEventListener("error", (event) => report(event.error ?? event.message, "unhandled"));
window.addEventListener("unhandledrejection", (event) => report(event.reason, "unhandled"));

const queryClient = new QueryClient({
  queryCache: new QueryCache({ onError: (error) => report(error, "query") }),
  mutationCache: new MutationCache({ onError: (error) => report(error, "mutation") }),
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

createRoot(root).render(
  <StrictMode>
    <ErrorBoundary onError={(error, componentStack) => report(error, "render", componentStack)}>
      <ApiProvider client={api}>
        <QueryClientProvider client={queryClient}>
          <App />
        </QueryClientProvider>
      </ApiProvider>
    </ErrorBoundary>
  </StrictMode>,
);
