// `/guide` layout: signed out, the landing header carries exactly Sign in and the clay Create account.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setUnauthorizedHandler } from "@/shared/api";

import GuideLayout from "./layout";

vi.mock("next/navigation", () => ({
  usePathname: () => "/guide",
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

beforeEach(() => {
  setUnauthorizedHandler(vi.fn());
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/me") return json(401, { error: { code: "not_authenticated", message: "Sign in." } });
      return json(200, { mock_mode: true, consent: { version: "v", text: "t" }, guide_steps: [] });
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  setUnauthorizedHandler(null);
});

describe("/guide layout", () => {
  it("signed out: the header nav is exactly Sign in and Create account (clay)", () => {
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <GuideLayout>
          <p>page</p>
        </GuideLayout>
      </QueryClientProvider>,
    );
    const nav = within(screen.getByRole("banner")).getByRole("navigation", { name: "Main" });
    const links = within(nav).getAllByRole("link");
    expect(links.map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["Sign in", "/signin"],
      ["Create account", "/signup"],
    ]);
    expect(links[1].getAttribute("class")?.split(/\s+/)).toContain("bg-clay");
    expect(links[0].getAttribute("class")?.split(/\s+/)).not.toContain("bg-clay");
  });
});
