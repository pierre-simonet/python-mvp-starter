// API client injection: the app passes the HTTP client, the tests an in-memory fake.

import { createContext, type ReactNode, use } from "react";
import type { ApiClient } from "./client.ts";

const ApiContext = createContext<ApiClient | undefined>(undefined);

export function ApiProvider({
  client,
  children,
}: Readonly<{ client: ApiClient; children: ReactNode }>): ReactNode {
  return <ApiContext value={client}>{children}</ApiContext>;
}

export function useApi(): ApiClient {
  const client = use(ApiContext);
  if (client === undefined) {
    throw new Error("useApi must be called inside an <ApiProvider>.");
  }
  return client;
}
