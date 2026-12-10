import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { App, MODULES } from "../src/app.tsx";
import { inMemoryApi } from "./support/in-memory-api.ts";
import { renderWithApi } from "./support/render.tsx";

describe("App", () => {
  it("shows the application name in the header", () => {
    renderWithApi(<App />, inMemoryApi());

    expect(
      screen.getByRole("heading", { level: 1, name: "Python MVP Starter" }),
    ).toBeInTheDocument();
  });

  it("shows one tab per module and opens the first one", () => {
    renderWithApi(<App />, inMemoryApi());

    const tabs = screen.getAllByRole("tab");
    expect(tabs.map((tab) => tab.textContent)).toEqual(MODULES.map((module) => module.label));
    expect(tabs[0]).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toBeInTheDocument();
  });
});
