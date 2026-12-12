import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { queryKeys, setUnauthorizedHandler } from "@/shared/api";

import { AccountPage } from ".";

const replace = vi.fn();
const push = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push }),
  usePathname: () => "/account",
}));

const ME = { email: "rory@example.com", analyses_count: 0, clips_count: 0 };
type Reply = Response | Error | Promise<Response>;

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const envelope = (code: string, status: number) => json({ error: { code, message: `server ${code}` } }, status);

let meReply: () => Reply;
let signoutReply: () => Reply;
let fetchMock: ReturnType<typeof vi.fn>;
const signoutCalls = () => fetchMock.mock.calls.filter(([url]) => url === "/api/auth/signout");
const unauthorized = vi.fn();

beforeEach(() => {
  replace.mockReset();
  push.mockReset();
  unauthorized.mockReset();
  setUnauthorizedHandler(unauthorized);
  meReply = () => json(ME);
  signoutReply = () => new Response(null, { status: 204 });
  fetchMock = vi.fn(async (url: string) => {
    const reply =
      url === "/api/me"
        ? meReply()
        : url === "/api/auth/signout"
          ? signoutReply()
          : url === "/api/analyses"
            ? json({ rows: [] })
            : new Error(`unexpected ${url}`);
    const settled = await reply;
    if (settled instanceof Error) throw settled;
    return settled;
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  setUnauthorizedHandler(null);
});

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const clear = vi.spyOn(client, "clear");
  const view = render(
    <QueryClientProvider client={client}>
      <AccountPage />
    </QueryClientProvider>,
  );
  return { client, clear, ...view };
}

const classesOf = (el: Element) => el.getAttribute("class")?.split(/\s+/) ?? [];
const signOutButton = () => screen.getByRole("button", { name: "Sign out" });

describe("AccountPage", () => {
  it("shows the Account title, the email in ink-2 and a secondary Sign out, no clay primary", async () => {
    const { container } = renderPage();
    expect(screen.getByRole("heading", { level: 1, name: "Account" })).toBeTruthy();
    const email = await screen.findByText("rory@example.com");
    expect(classesOf(email)).toEqual(expect.arrayContaining(["type-body", "text-ink-2"]));
    expect(signOutButton().getAttribute("data-variant")).toBe("secondary");
    expect(container.querySelector("[data-variant='primary']")).toBeNull();
    expect(container.querySelector("main")).toBeNull();
    // Phone: the action is pushed to the end of the content column.
    expect(classesOf(signOutButton().parentElement!)).toEqual(expect.arrayContaining(["mt-auto", "md:mt-2"]));
  });

  it("holds the final layout with dashed placeholders while /api/me loads", () => {
    meReply = () => new Promise<Response>(() => {});
    const { container } = renderPage();
    expect(screen.getByRole("heading", { level: 1, name: "Account" })).toBeTruthy();
    const boxes = container.querySelectorAll("[data-slot='placeholder']");
    expect(boxes).toHaveLength(3); // email line + two buttons
    for (const box of Array.from(boxes)) {
      expect(box.querySelector("rect")?.getAttribute("stroke-dasharray")).toBe("5 4");
    }
    expect(screen.queryByRole("button", { name: "Sign out" })).toBeNull();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("shows the load-failure line on a non-401 failure, and Try again refetches", async () => {
    let calls = 0;
    meReply = () => (++calls === 1 ? envelope("internal_error", 500) : json(ME));
    const user = userEvent.setup();
    renderPage();
    expect(await screen.findByText("Couldn't load this. Try again.")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("rory@example.com")).toBeTruthy();
  });

  it("signs out: POST with the CSRF header, goes to / and clears the cache once it leaves the page", async () => {
    const user = userEvent.setup();
    const { client, clear, unmount } = renderPage();
    await screen.findByText("rory@example.com");
    await user.click(signOutButton());
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
    const [url, init] = signoutCalls()[0];
    expect(url).toBe("/api/auth/signout");
    expect(init.method).toBe("POST");
    expect(init.headers["X-Requested-With"]).toBe("aicoach");
    expect(init.credentials).toBe("same-origin");
    // Still on the page: the cache is kept, so the mounted /api/me query does not refetch (401 →
    // /signin?next=…) before the navigation lands.
    expect(clear).not.toHaveBeenCalled();
    expect(signOutButton().hasAttribute("disabled")).toBe(true);
    unmount();
    expect(clear).toHaveBeenCalledTimes(1);
    expect(client.getQueryData(queryKeys.me)).toBeUndefined();
    expect(push).not.toHaveBeenCalled();
    expect(replace).toHaveBeenCalledTimes(1);
    expect(unauthorized).not.toHaveBeenCalled();
  });

  it.each(["session_invalid", "not_authenticated"])("a signed-out 401 (%s) still ends on /", async (code) => {
    signoutReply = () => envelope(code, 401);
    const user = userEvent.setup();
    const { clear, unmount } = renderPage();
    await screen.findByText("rory@example.com");
    await user.click(signOutButton());
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
    expect(unauthorized).not.toHaveBeenCalled();
    expect(screen.queryByRole("alert")).toBeNull();
    unmount();
    expect(clear).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["a network error", () => new TypeError("Failed to fetch")],
    ["a 500", () => envelope("internal_error", 500)],
    ["a 403", () => envelope("csrf_header_missing", 403)],
  ])("on %s shows the failure line, re-enables the button and stays signed in", async (_, reply) => {
    signoutReply = reply;
    const user = userEvent.setup();
    const { clear, unmount } = renderPage();
    await screen.findByText("rory@example.com");
    await user.click(signOutButton());
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("Couldn't sign you out. Try again.");
    expect(signOutButton().hasAttribute("disabled")).toBe(false);
    expect(replace).not.toHaveBeenCalled();
    unmount();
    expect(clear).not.toHaveBeenCalled();
  });

  it("disables Delete account while sign-out is in flight, so no dialog opens", async () => {
    let finish: (r: Response) => void = () => {};
    signoutReply = () => new Promise<Response>((resolve) => (finish = resolve));
    const user = userEvent.setup();
    renderPage();
    await screen.findByText("rory@example.com");
    await user.click(signOutButton());
    const deleteButton = screen.getByRole("button", { name: "Delete account" });
    await waitFor(() => expect(deleteButton.hasAttribute("disabled")).toBe(true));
    await user.click(deleteButton);
    expect(screen.queryByRole("dialog")).toBeNull();
    finish(new Response(null, { status: 204 }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
  });

  it("disables Sign out while the request is in flight", async () => {
    let finish: (r: Response) => void = () => {};
    signoutReply = () => new Promise<Response>((resolve) => (finish = resolve));
    const user = userEvent.setup();
    renderPage();
    await screen.findByText("rory@example.com");
    await user.click(signOutButton());
    await waitFor(() => expect(signOutButton().hasAttribute("disabled")).toBe(true));
    await user.click(signOutButton());
    expect(signoutCalls()).toHaveLength(1);
    finish(new Response(null, { status: 204 }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
  });
});
