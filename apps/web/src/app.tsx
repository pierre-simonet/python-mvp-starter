import type { ReactNode } from "react";
import { Toaster } from "@/components/ui/sonner.tsx";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs.tsx";
import { CategoriesPage } from "@/features/category/categories-page.tsx";

type AppModule = Readonly<{ value: string; label: string; page: ReactNode }>;

/** One tab per module; the first one opens. A new module adds one entry here, nothing else. */
export const MODULES: readonly AppModule[] = [
  // Reference slice: the pattern `/slice` copies. Remove it with the checklist in /slice.
  { value: "categories", label: "Categories", page: <CategoriesPage /> },
];

export function App(): ReactNode {
  return (
    <div className="min-h-svh bg-background">
      <header className="border-b">
        <div className="mx-auto flex max-w-7xl items-center px-6 py-4">
          <h1 className="font-semibold text-lg">Python MVP Starter</h1>
        </div>
      </header>
      {/* 7xl: a list with a few columns of model output still fits without wrapping. */}
      <main className="mx-auto max-w-7xl px-6 py-8">
        <Tabs defaultValue={MODULES[0]?.value}>
          <TabsList>
            {MODULES.map((module) => (
              <TabsTrigger key={module.value} value={module.value}>
                {module.label}
              </TabsTrigger>
            ))}
          </TabsList>
          {MODULES.map((module) => (
            <TabsContent key={module.value} value={module.value}>
              {module.page}
            </TabsContent>
          ))}
        </Tabs>
      </main>
      <Toaster richColors />
    </div>
  );
}
