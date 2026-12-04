import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import NewSwingPage, { instant, metadata } from "./page";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  usePathname: () => "/swing/new",
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("/swing/new", () => {
  it("mounts the upload slice's New swing view inside the shell, no own <main>", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => new Promise<Response>(() => {})),
    );
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const { container } = render(
      <QueryClientProvider client={client}>
        <NewSwingPage />
      </QueryClientProvider>,
    );
    const h1 = screen.getByRole("heading", { level: 1, name: "New swing" });
    expect(h1.closest("[data-slot='page-header']")).not.toBeNull();
    // While config and me load: dashed placeholders in the final layout.
    expect(container.querySelector("[data-slot='new-swing-placeholders']")).not.toBeNull();
    expect(container.querySelector("main")).toBeNull();
    expect(metadata.title).toBe("New swing · AIcoach");
    expect(instant).toBe(false);
  });
});
