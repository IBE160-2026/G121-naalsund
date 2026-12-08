// The protected (app) group with the real Providers: guard, 401 redirect, placeholders, load failure.
import { QueryClient } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { apiGet, setUnauthorizedHandler } from "@/shared/api";

import AccountRoute, { instant as accountInstant, metadata as accountMetadata } from "./(app)/account/page";
import CompareRoute, {
  instant as compareInstant,
  metadata as compareMetadata,
} from "./(app)/history/compare/page";
import HistoryRoute, { instant as historyInstant, metadata as historyMetadata } from "./(app)/history/page";
import AppLayout, { instant as layoutInstant } from "./(app)/layout";
import NewSwingPage from "./(app)/swing/new/page";
import NotFound, { metadata as notFoundMetadata } from "./not-found";
import { Providers } from "./providers";
import SigninRoute, { metadata as signinMetadata } from "./signin/page";

const replace = vi.fn();
const push = vi.fn();
let pathname = "/swing/new";
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push }),
  usePathname: () => pathname,
  useSearchParams: () => new URLSearchParams(window.location.search),
}));

const ME = { email: "rory@example.com", analyses_count: 0, clips_count: 0 };
type Reply = Response | Error;

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const envelope = (code: string, status: number) => json({ error: { code, message: `server ${code}` } }, status);

let meReplies: Reply[];
let fetchMock: ReturnType<typeof vi.fn>;
const meCalls = () => fetchMock.mock.calls.filter(([url]) => url === "/api/me").length;

beforeEach(() => {
  replace.mockReset();
  push.mockReset();
  pathname = "/swing/new";
  window.history.replaceState(null, "", "/swing/new");
  meReplies = [json(ME)];
  fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/me") {
      const next = meReplies.length > 1 ? meReplies.shift()! : meReplies[0];
      if (next instanceof Error) throw next;
      return next.clone();
    }
    if (url === "/api/config") return json({ mock_mode: true, consent: { version: "v", text: "t" } });
    if (url === "/api/clips") return json({ rows: [], count: 0, limit: 50 });
    throw new Error(`unexpected ${url}`);
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  setUnauthorizedHandler(null);
});

function renderProtected() {
  return render(
    <Providers>
      <AppLayout>
        <NewSwingPage />
      </AppLayout>
    </Providers>,
  );
}

const placeholders = (container: HTMLElement) => container.querySelectorAll("[data-slot='placeholder']");

describe("protected (app) pages", () => {
  it("render the page for a signed-in player", async () => {
    renderProtected();
    expect(await screen.findByRole("heading", { level: 1, name: "New swing" })).toBeTruthy();
    expect(replace).not.toHaveBeenCalled();
  });

  it("show dashed placeholders shaped like the page while /api/me loads, never a spinner", () => {
    meReplies = [];
    fetchMock.mockImplementation(() => new Promise<Response>(() => {}));
    const { container } = renderProtected();
    const boxes = placeholders(container);
    expect(boxes).toHaveLength(2); // title line + content box
    expect(boxes[0].className).toContain("h-[36px]");
    expect(boxes[1].className).toContain("h-[240px]");
    for (const box of Array.from(boxes)) {
      expect(box.querySelector("rect")?.getAttribute("stroke-dasharray")).toBe("5 4");
    }
    expect(screen.queryByRole("heading", { name: "New swing" })).toBeNull();
    expect(screen.queryByRole("progressbar")).toBeNull();
    expect(container.querySelector("[class*='animate-spin']")).toBeNull();
  });

  it.each([
    ["/swing/new", "", "/signin?next=%2Fswing%2Fnew"],
    ["/swing/new", "?x=1", "/signin?next=%2Fswing%2Fnew%3Fx%3D1"],
    ["/account", "?x=1", "/signin?next=%2Faccount%3Fx%3D1"],
    ["/history", "", "/signin?next=%2Fhistory"],
    ["/history/compare", "?a=x&b=y", "/signin?next=%2Fhistory%2Fcompare%3Fa%3Dx%26b%3Dy"],
  ])("signed out on %s%s: clear the cache and go to %s, placeholders meanwhile", async (path, query, target) => {
    pathname = path;
    window.history.replaceState(null, "", path + query);
    meReplies = [envelope("not_authenticated", 401)];
    const clear = vi.spyOn(QueryClient.prototype, "clear");
    const { container } = renderProtected();
    await waitFor(() => expect(replace).toHaveBeenCalledWith(target));
    expect(clear).toHaveBeenCalled();
    expect(clear.mock.invocationCallOrder[0]).toBeLessThan(replace.mock.invocationCallOrder[0]);
    expect(placeholders(container).length).toBeGreaterThan(0);
    expect(screen.queryByText("Couldn't load this. Try again.")).toBeNull();
    // One redirect per location, however many 401s arrive while it is under way.
    await new Promise((r) => setTimeout(r, 20));
    expect(replace).toHaveBeenCalledTimes(1);
  });

  it("re-arms the redirect after the path changes away and back", async () => {
    meReplies = [envelope("not_authenticated", 401)];
    const tree = () => (
      <Providers>
        <AppLayout>
          <NewSwingPage />
        </AppLayout>
      </Providers>
    );
    const { rerender } = render(tree());
    await waitFor(() => expect(replace).toHaveBeenCalledTimes(1));
    await expect(apiGet("/api/me")).rejects.toMatchObject({ status: 401 });
    expect(replace).toHaveBeenCalledTimes(1); // still the same location: no second redirect

    pathname = "/signin";
    window.history.replaceState(null, "", "/signin?next=%2Fswing%2Fnew");
    rerender(tree());
    pathname = "/swing/new";
    window.history.replaceState(null, "", "/swing/new");
    rerender(tree());

    await expect(apiGet("/api/me")).rejects.toMatchObject({ status: 401 });
    expect(replace).toHaveBeenCalledTimes(2);
    expect(replace).toHaveBeenLastCalledWith("/signin?next=%2Fswing%2Fnew");
  });

  it("treats session_invalid like not_authenticated", async () => {
    meReplies = [envelope("session_invalid", 401)];
    renderProtected();
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/signin?next=%2Fswing%2Fnew"));
  });

  it("show the load-failure line on a 500 and refetch on Try again", async () => {
    meReplies = [envelope("internal_error", 500), envelope("internal_error", 500), json(ME)];
    const user = userEvent.setup();
    renderProtected();
    expect(await screen.findByText("Couldn't load this. Try again.", {}, { timeout: 3000 })).toBeTruthy();
    expect(replace).not.toHaveBeenCalled();
    const before = meCalls();
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { level: 1, name: "New swing" })).toBeTruthy();
    expect(meCalls()).toBeGreaterThan(before);
  });

  it("show the load-failure line when the network fails", async () => {
    meReplies = [new TypeError("Failed to fetch")];
    renderProtected();
    expect(await screen.findByText("Couldn't load this. Try again.", {}, { timeout: 3000 })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Try again" }).getAttribute("data-variant")).toBe("secondary");
  });

  it("any API call that answers 401 later in the session clears the cache and redirects", async () => {
    renderProtected();
    await screen.findByRole("heading", { level: 1, name: "New swing" });
    const clear = vi.spyOn(QueryClient.prototype, "clear");
    meReplies = [envelope("not_authenticated", 401)];
    await expect(apiGet("/api/me")).rejects.toMatchObject({ status: 401 });
    expect(clear).toHaveBeenCalledTimes(1);
    expect(replace).toHaveBeenCalledWith("/signin?next=%2Fswing%2Fnew");
  });

  it("never redirects from the sign-in page itself", async () => {
    pathname = "/signin";
    window.history.replaceState(null, "", "/signin?next=%2Fswing%2Fnew");
    render(
      <Providers>
        <SigninRoute />
      </Providers>,
    );
    meReplies = [envelope("not_authenticated", 401)];
    await expect(apiGet("/api/me")).rejects.toMatchObject({ status: 401 });
    expect(replace).not.toHaveBeenCalled();
    expect(screen.getByRole("heading", { level: 1, name: "Welcome back" })).toBeTruthy();
  });
});

describe("app routes", () => {
  it("/signin renders the sign-in page with its title", () => {
    render(
      <Providers>
        <SigninRoute />
      </Providers>,
    );
    expect(screen.getByRole("heading", { level: 1, name: "Welcome back" })).toBeTruthy();
    expect(signinMetadata.title).toBe("Sign in · AIcoach");
  });

  it("/account renders the account page inside the shell with its title", async () => {
    pathname = "/account";
    window.history.replaceState(null, "", "/account");
    const { container } = render(
      <Providers>
        <AppLayout>
          <AccountRoute />
        </AppLayout>
      </Providers>,
    );
    expect(await screen.findByText("rory@example.com")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1, name: "Account" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("link", { name: "Account" }).getAttribute("aria-current")).toBe("page");
    expect(await within(nav).findByText("Mock mode")).toBeTruthy();
    expect(container.querySelectorAll("main")).toHaveLength(1);
    expect(accountMetadata.title).toBe("Account · AIcoach");
    expect(accountInstant).toBe(false);
    expect(layoutInstant).toBe(false);
  });

  it("/history renders the history page inside the shell with its title (flag on)", async () => {
    pathname = "/history";
    window.history.replaceState(null, "", "/history");
    fetchMock.mockImplementation(async (url: string) => {
      if (url === "/api/me") return json(ME);
      if (url === "/api/config") return json({ mock_mode: true, history_enabled: true, consent: { version: "v", text: "t" } });
      if (url === "/api/clips") return json({ rows: [], count: 0, limit: 50 });
      if (url === "/api/analyses") return json({ rows: [] });
      throw new Error(`unexpected ${url}`);
    });
    render(
      <Providers>
        <AppLayout>
          <HistoryRoute />
        </AppLayout>
      </Providers>,
    );
    expect(await screen.findByText("No analyses yet.")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1, name: "Your analyses" })).toBeTruthy();
    expect(historyMetadata.title).toBe("Your analyses · AIcoach");
    expect(historyInstant).toBe(false);
  });

  it("/history/compare renders the compare page inside the shell with its title (flag on)", async () => {
    pathname = "/history/compare";
    window.history.replaceState(null, "", "/history/compare?a=x&b=y");
    const side = (id: string) => ({ analysis_id: id, created_at: "2026-11-09T12:00:00Z", main_finding_label: null, clip_deleted: false });
    fetchMock.mockImplementation(async (url: string) => {
      if (url === "/api/me") return json(ME);
      if (url === "/api/config") return json({ mock_mode: true, history_enabled: true, consent: { version: "v", text: "t" } });
      if (url === "/api/clips") return json({ rows: [], count: 0, limit: 50 });
      if (url === "/api/analyses/compare?a=x&b=y") return json({ older: side("x"), newer: side("y"), measurements: [] });
      throw new Error(`unexpected ${url}`);
    });
    render(
      <Providers>
        <AppLayout>
          <CompareRoute />
        </AppLayout>
      </Providers>,
    );
    expect(await screen.findByText("These two analyses have no measurement in common.")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1, name: "Compare analyses" })).toBeTruthy();
    expect(compareMetadata.title).toBe("Compare analyses · AIcoach");
    expect(compareInstant).toBe(false);
  });

  it("composes the Evidence area: the panel on /swing/new and the phone chip in the top bar; none on /account", async () => {
    vi.stubGlobal("matchMedia", (query: string) => ({
      matches: true,
      media: query,
      addEventListener: () => {},
      removeEventListener: () => {},
    }));
    const { container } = renderProtected();
    const aside = await waitFor(() => {
      const el = container.querySelector("aside[data-slot='evidence']");
      expect(el).not.toBeNull();
      return el as HTMLElement;
    });
    expect(within(aside).getByText("0 pins · Nothing measured yet.")).toBeTruthy();
    const chip = container.querySelector("[data-slot='top-bar-right'] [data-slot='evidence-chip']")!;
    expect(chip.getAttribute("class")?.split(/\s+/)).toContain("md:hidden");
    cleanup();

    pathname = "/account";
    window.history.replaceState(null, "", "/account");
    const account = render(
      <Providers>
        <AppLayout>
          <AccountRoute />
        </AppLayout>
      </Providers>,
    );
    expect(await screen.findByText("rory@example.com")).toBeTruthy();
    expect(account.container.querySelector("aside[data-slot='evidence']")).toBeNull();
    expect(account.container.querySelector("[data-slot='evidence-chip']")).toBeNull();
  });

  it("composes the rail's recent swings and points the wordmark at the newest thread", async () => {
    const created = new Date().toISOString();
    const clipRow = (id: string) => ({
      row_id: `c-${id}`, clip_id: `c-${id}`, analysis_id: `a-${id}`, created_at: created, state: "result",
      main_finding_label: "Early extension", band: "high", playback_state: "ready", thumbnail_url: `/api/clips/c-${id}/thumb`,
    }); // prettier-ignore
    fetchMock.mockImplementation(async (url: string) => {
      if (url === "/api/me") return json(ME);
      if (url === "/api/config") return json({ mock_mode: true, consent: { version: "v", text: "t" } });
      if (url === "/api/clips") return json({ rows: [clipRow("1"), clipRow("2")], count: 2, limit: 50 });
      throw new Error(`unexpected ${url}`);
    });
    const { container } = renderProtected();
    await waitFor(() => expect(container.querySelectorAll("[data-slot='rail'] [data-slot='rail-swing-row']")).toHaveLength(2));
    const links = Array.from(container.querySelectorAll("[data-slot='rail'] [data-slot='rail-swing-row']"));
    expect(links.map((l) => l.getAttribute("href"))).toEqual(["/swing/a-1", "/swing/a-2"]);
    expect(container.querySelector("[data-slot='rail'] a[aria-label='AIcoach']")!.getAttribute("href")).toBe("/swing/a-1");
    expect(container.querySelector("[data-slot='top-bar'] a[aria-label='AIcoach']")!.getAttribute("href")).toBe("/swing/a-1");
  });

  it("shows the shell at once and the guard's placeholders inside its <main>", () => {
    meReplies = [];
    fetchMock.mockImplementation((url: string) =>
      url === "/api/config"
        ? Promise.resolve(json({ mock_mode: true, consent: { version: "v", text: "t" } }))
        : new Promise<Response>(() => {}),
    );
    const { container } = renderProtected();
    expect(screen.getByRole("navigation", { name: "Main" })).toBeTruthy();
    const mains = container.querySelectorAll("main");
    expect(mains).toHaveLength(1);
    expect(mains[0].querySelectorAll("[data-slot='placeholder']")).toHaveLength(2);
  });

  it("not-found renders the shared view with its title", () => {
    render(<NotFound />);
    expect(screen.getByRole("heading", { level: 1, name: "This analysis doesn't exist or isn't yours." })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Go to your swings" }).getAttribute("href")).toBe("/library");
    expect(notFoundMetadata.title).toBe("Not found · AIcoach");
  });
});
