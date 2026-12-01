import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, queryKeys } from "@/shared/api";

import Home from "./page";
import { Providers, shouldRetry } from "./providers";

vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: vi.fn() }), usePathname: () => "/" }));

function stubConfig(mockMode: boolean) {
  const fetchMock = vi.fn(async () =>
    new Response(JSON.stringify({ mock_mode: mockMode }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Home placeholder", () => {
  it("renders the AIcoach heading and Mock mode from /api/config", async () => {
    const fetchMock = stubConfig(true);
    render(
      <Providers>
        <Home />
      </Providers>,
    );
    const heading = screen.getByRole("heading", { level: 1, name: "AIcoach" });
    // The h1 wraps the 34px sign-in wordmark (coach mark + "AI" + "coach").
    expect(heading.querySelector(".type-wordmark-large")).not.toBeNull();
    expect(heading.querySelector("svg[aria-hidden='true']")).not.toBeNull();
    const mock = await screen.findByText("Mock mode");
    expect(mock.className.split(" ")).toEqual(expect.arrayContaining(["type-meta", "text-ink-2"]));
    expect(fetchMock).toHaveBeenCalledWith("/api/config", expect.objectContaining({ method: "GET" }));
  });

  it("shows no Mock mode label once the config says mock_mode is false", async () => {
    stubConfig(false);
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <Home />
      </QueryClientProvider>,
    );
    await waitFor(() => expect(client.getQueryState(queryKeys.config)?.status).toBe("success"));
    expect(client.getQueryData(queryKeys.config)).toEqual({ mock_mode: false });
    expect(screen.getByRole("heading", { level: 1, name: "AIcoach" })).toBeTruthy();
    expect(screen.queryByText("Mock mode")).toBeNull();
  });
});

describe("query retry policy", () => {
  it("never retries a 4xx ApiError and retries other failures once", () => {
    expect(shouldRetry(0, new ApiError(404, "not_found", "x"))).toBe(false);
    expect(shouldRetry(0, new ApiError(422, "validation_error", "x"))).toBe(false);
    expect(shouldRetry(0, new ApiError(503, "database_unavailable", "x"))).toBe(true);
    expect(shouldRetry(0, new TypeError("Failed to fetch"))).toBe(true);
    expect(shouldRetry(1, new TypeError("Failed to fetch"))).toBe(false);
  });
});
