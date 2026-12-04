import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError, queryKeys, setUnauthorizedHandler } from "@/shared/api";

import Home from "./page";
import { shouldRetry } from "./providers";

const replace = vi.fn();
const onUnauthorized = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }), usePathname: () => "/" }));

const json = (status: number, body: unknown) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

/** `/api/config` answers mock mode; `/api/me` answers what `me` returns. */
function stubApi(me: () => Response | Promise<Response>) {
  const fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/me") return me();
    return json(200, { mock_mode: true });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderHome() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <Home />
    </QueryClientProvider>,
  );
  return client;
}

beforeEach(() => {
  replace.mockReset();
  onUnauthorized.mockReset();
  setUnauthorizedHandler(onUnauthorized);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  setUnauthorizedHandler(null);
});

describe("/ composes the landing and the signed-in redirect", () => {
  it("renders the landing (header, hero h1, one main)", async () => {
    stubApi(() => json(401, { error: { code: "not_authenticated", message: "Sign in." } }));
    renderHome();
    expect(screen.getByRole("banner")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
      "Send one swing. Hear what a coach would tell you.",
    );
    expect(document.querySelectorAll("main")).toHaveLength(1);
    await screen.findByText("Mock mode");
  });

  it("sends a signed-in visitor to /swing/new", async () => {
    const fetchMock = stubApi(() => json(200, { email: "a@example.com" }));
    renderHome();
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/swing/new"));
    expect(fetchMock).toHaveBeenCalledWith("/api/me", expect.objectContaining({ method: "GET" }));
  });

  it("ignores a signed-in /api/me left in the cache by the page just left (sign out, delete) when the refetch is 401", async () => {
    stubApi(() => json(401, { error: { code: "not_authenticated", message: "Sign in." } }));
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(queryKeys.me, { email: "gone@example.com", analyses_count: 0, clips_count: 0 });
    render(
      <QueryClientProvider client={client}>
        <Home />
      </QueryClientProvider>,
    );
    await waitFor(() => expect(client.getQueryState(queryKeys.me)?.status).toBe("error"));
    expect(replace).not.toHaveBeenCalled();
    expect(onUnauthorized).not.toHaveBeenCalled();
  });

  it("still sends a visitor with a cached player on once the refetch confirms it", async () => {
    stubApi(() => json(200, { email: "a@example.com", analyses_count: 0, clips_count: 0 }));
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    client.setQueryData(queryKeys.me, { email: "a@example.com", analyses_count: 0, clips_count: 0 });
    render(
      <QueryClientProvider client={client}>
        <Home />
      </QueryClientProvider>,
    );
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/swing/new"));
  });

  it("leaves a signed-out visitor (401) on the landing with no error and no redirect", async () => {
    stubApi(() => json(401, { error: { code: "not_authenticated", message: "Sign in." } }));
    const client = renderHome();
    await waitFor(() => expect(client.getQueryState(queryKeys.me)?.status).toBe("error"));
    expect(replace).not.toHaveBeenCalled();
    expect(onUnauthorized).not.toHaveBeenCalled();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByRole("heading", { level: 1 })).toBeTruthy();
  });

  it("ignores any other /api/me failure (500, network) and keeps the landing", async () => {
    stubApi(() => json(500, { error: { code: "internal_error", message: "x" } }));
    const client = renderHome();
    await waitFor(() => expect(client.getQueryState(queryKeys.me)?.status).toBe("error"));
    cleanup();
    stubApi(() => Promise.reject(new TypeError("Failed to fetch")));
    const client2 = renderHome();
    await waitFor(() => expect(client2.getQueryState(queryKeys.me)?.status).toBe("error"));
    expect(replace).not.toHaveBeenCalled();
    expect(screen.getByRole("heading", { level: 1 })).toBeTruthy();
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
