import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { CategoriesPage } from "../../../src/features/category/categories-page.tsx";
import { FAKE_REQUEST_ID, inMemoryApi } from "../../support/in-memory-api.ts";
import { renderWithApi } from "../../support/render.tsx";

const rent = {
  id: "0190a6f1-0000-7000-8000-000000000001",
  name: "Rent",
  kind: "expense",
  createdAt: "2026-01-15T09:30:00.000Z",
} as const;

describe("CategoriesPage", () => {
  it("shows a message when there are no categories", async () => {
    renderWithApi(<CategoriesPage />, inMemoryApi());

    expect(await screen.findByText("No categories yet.")).toBeInTheDocument();
  });

  it("lists the existing categories", async () => {
    renderWithApi(<CategoriesPage />, inMemoryApi({ categories: [rent] }));

    expect(await screen.findByRole("cell", { name: "Rent" })).toBeInTheDocument();
    expect(screen.getByText("Cash out", { selector: "[data-slot=badge]" })).toBeInTheDocument();
  });

  it("creates a category and adds it to the list", async () => {
    const user = userEvent.setup();
    renderWithApi(<CategoriesPage />, inMemoryApi());

    await user.type(screen.getByLabelText("Name"), "Subscriptions");
    await user.click(screen.getByRole("button", { name: "Create category" }));

    expect(await screen.findByRole("cell", { name: "Subscriptions" })).toBeInTheDocument();
    expect(screen.getByLabelText("Name")).toHaveValue("");
  });

  it("shows the API error when the name is already taken", async () => {
    const user = userEvent.setup();
    renderWithApi(<CategoriesPage />, inMemoryApi({ categories: [rent] }));

    await user.type(screen.getByLabelText("Name"), "rent");
    await user.click(screen.getByRole("button", { name: "Create category" }));

    expect(await screen.findByText('Category "rent" already exists.')).toBeInTheDocument();
    // The request ID, so a screenshot is enough to find the API log lines.
    expect(screen.getByText(`Reference: ${FAKE_REQUEST_ID}`)).toBeInTheDocument();
  });

  it("rejects an empty name without calling the API", async () => {
    const user = userEvent.setup();
    renderWithApi(<CategoriesPage />, inMemoryApi());

    await user.click(screen.getByRole("button", { name: "Create category" }));

    expect(
      await screen.findByText("Name is required (80 characters at most)."),
    ).toBeInTheDocument();
  });
});
