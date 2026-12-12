// The guide pages inside the signed-in app shell: they tell the phone top bar the title "Filming
// guide"; a step page adds the Back target `/guide`, the overview keeps the ≡ menu.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PublicOrShellFrame } from "@/shared/layout";

import { GuideOverview, GuideStepPage } from ".";

vi.mock("next/navigation", () => ({
  usePathname: () => "/guide",
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

beforeEach(() => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/me") return json(200, { email: "a@example.com", analyses_count: 0, clips_count: 0 });
      if (url === "/api/config") return json(200, { mock_mode: true, consent: { version: "v", text: "t" }, guide_steps: [] });
      throw new Error(`unexpected ${url}`);
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function topBarFor(page: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const { container } = render(
    <QueryClientProvider client={client}>
      <PublicOrShellFrame links={[]}>{page}</PublicOrShellFrame>
    </QueryClientProvider>,
  );
  await waitFor(() => expect(container.querySelector("[data-slot='top-bar']")).not.toBeNull());
  return container.querySelector("[data-slot='top-bar']") as HTMLElement;
}

describe("guide pages in the signed-in shell", () => {
  it("a step page shows the title Filming guide and a Back link to /guide", async () => {
    const bar = await topBarFor(<GuideStepPage slug="distance" />);
    await waitFor(() => expect(bar.querySelector("[data-slot='top-bar-title']")?.textContent).toBe("Filming guide"));
    expect(within(bar).getByRole("link", { name: "Back" }).getAttribute("href")).toBe("/guide");
    expect(within(bar).queryByRole("button", { name: "Menu" })).toBeNull();
  });

  it("the overview shows the title Filming guide and the ≡ Menu button, no back link", async () => {
    const bar = await topBarFor(<GuideOverview />);
    await waitFor(() => expect(bar.querySelector("[data-slot='top-bar-title']")?.textContent).toBe("Filming guide"));
    expect(within(bar).getByRole("button", { name: "Menu" })).toBeTruthy();
    expect(within(bar).queryByRole("link", { name: "Back" })).toBeNull();
  });
});
