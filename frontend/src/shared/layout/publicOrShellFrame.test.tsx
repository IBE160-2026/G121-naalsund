// The public guide's frame: landing header signed out (or while /api/me fails), app shell signed in.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { setUnauthorizedHandler } from "@/shared/api";

import { PageHeader, PublicOrShellFrame } from ".";

vi.mock("next/navigation", () => ({
  usePathname: () => "/guide",
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

const LINKS = [
  { href: "/signin", label: "Sign in" },
  { href: "/signup", label: "Create account", variant: "primary" as const },
];

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const onUnauthorized = vi.fn();

function stubMe(me: () => Response) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/me") return me();
      if (url === "/api/config") return json(200, { mock_mode: true, consent: { version: "v", text: "t" }, guide_steps: [] });
      throw new Error(`unexpected ${url}`);
    }),
  );
}

function renderFrame() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <PublicOrShellFrame links={LINKS}>
        <PageHeader title="Guide page" backHref="/guide" />
      </PublicOrShellFrame>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  onUnauthorized.mockReset();
  setUnauthorizedHandler(onUnauthorized);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  setUnauthorizedHandler(null);
});

describe("PublicOrShellFrame", () => {
  it("signed out: the landing header with Sign in / Create account and one main; no redirect", async () => {
    stubMe(() => json(401, { error: { code: "not_authenticated", message: "Sign in." } }));
    const { container } = renderFrame();
    const banner = screen.getByRole("banner");
    const links = within(within(banner).getByRole("navigation", { name: "Main" })).getAllByRole("link");
    expect(links.map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["Sign in", "/signin"],
      ["Create account", "/signup"],
    ]);
    expect(within(banner).getByRole("link", { name: "AIcoach" }).getAttribute("href")).toBe("/");
    expect(document.querySelectorAll("main")).toHaveLength(1);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Guide page");
    await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalledWith("/api/me", expect.anything()));
    await new Promise((r) => setTimeout(r, 0));
    expect(container.querySelector("[data-slot='app-shell']")).toBeNull();
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it("keeps the landing variant when /api/me fails", async () => {
    stubMe(() => json(500, { error: { code: "internal_error", message: "x" } }));
    const { container } = renderFrame();
    await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled());
    await new Promise((r) => setTimeout(r, 0));
    expect(container.querySelector("[data-slot='landing-header']")).not.toBeNull();
    expect(container.querySelector("[data-slot='app-shell']")).toBeNull();
  });

  it("signed in: the app shell with the rail (Filming guide) and the page inside its one main", async () => {
    stubMe(() => json(200, { email: "a@example.com", analyses_count: 0, clips_count: 0 }));
    const { container } = renderFrame();
    await waitFor(() => expect(container.querySelector("[data-slot='app-shell']")).not.toBeNull());
    expect(container.querySelector("[data-slot='landing-header']")).toBeNull();
    const rail = container.querySelector("[data-slot='rail']") as HTMLElement;
    const guide = within(rail).getByRole("link", { name: "Filming guide" });
    expect(guide.getAttribute("href")).toBe("/guide");
    expect(guide.getAttribute("aria-current")).toBe("page");
    expect(document.querySelectorAll("main")).toHaveLength(1);
    expect(within(document.querySelector("main") as HTMLElement).getByRole("heading", { level: 1 })).toBeTruthy();
    // The page's back target reaches the phone top bar.
    expect(within(container.querySelector("[data-slot='top-bar']") as HTMLElement).getByRole("link", { name: "Back" }).getAttribute("href")).toBe("/guide");
  });
});
