import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { queryKeys, setUnauthorizedHandler } from "@/shared/api";

import { AccountPage } from ".";
import { ACCOUNT_COPY, analysesLabel, clipsLabel } from "./copy";

const replace = vi.fn();
const push = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push }),
  usePathname: () => "/account",
}));

type Me = { email: string; analyses_count: number; clips_count: number };
type Reply = Response | Error | Promise<Response>;

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const envelope = (code: string, status: number) => json({ error: { code, message: `server ${code}` } }, status);

let me: Me;
let analysesRows: unknown[];
let deleteReply: () => Reply;
let fetchMock: ReturnType<typeof vi.fn>;
const meGets = () => fetchMock.mock.calls.filter(([url, init]) => url === "/api/me" && init?.method !== "DELETE");
const deleteCalls = () => fetchMock.mock.calls.filter(([url, init]) => url === "/api/me" && init?.method === "DELETE");
const unauthorized = vi.fn();

beforeEach(() => {
  replace.mockReset();
  push.mockReset();
  unauthorized.mockReset();
  setUnauthorizedHandler(unauthorized);
  me = { email: "rory@example.com", analyses_count: 0, clips_count: 0 };
  analysesRows = [];
  deleteReply = () => new Response(null, { status: 204 });
  fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const reply =
      url === "/api/analyses"
        ? json({ rows: analysesRows })
        : url !== "/api/me"
          ? new Error(`unexpected ${url}`)
          : init?.method === "DELETE"
            ? deleteReply()
            : json(me);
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
const deleteButton = () => screen.getByRole("button", { name: "Delete account" });
const confirmButton = () => screen.getByRole("button", { name: "Delete everything" });
const keepButton = () => screen.getByRole("button", { name: "Keep my account" });

async function openSheet() {
  const user = userEvent.setup();
  const view = renderPage();
  await screen.findByText("rory@example.com");
  await user.click(deleteButton());
  const dialog = await screen.findByRole("dialog", { name: "Delete your account?" });
  return { user, dialog, ...view };
}

describe("copy", () => {
  it.each([
    [0, "0 analyses", 0, "0 swing clips"],
    [1, "1 analysis", 1, "1 swing clip"],
    [2, "2 analyses", 3, "3 swing clips"],
  ])("counts %i → %s, %i → %s", (a, aLabel, c, cLabel) => {
    expect(analysesLabel(a)).toBe(aLabel);
    expect(clipsLabel(c)).toBe(cLabel);
    expect(ACCOUNT_COPY.deleteConsequences(a, c)).toBe(
      `This removes ${aLabel} with their results and key frames, and ${cLabel}. ` +
        "It cannot be undone, and you will not be able to sign in again.",
    );
  });
});

describe("Delete account", () => {
  it("is a secondary button below Sign out, described by its meta line; no clay primary", async () => {
    const { container } = renderPage();
    await screen.findByText("rory@example.com");
    const signOut = screen.getByRole("button", { name: "Sign out" });
    const button = deleteButton();
    expect(button.getAttribute("data-variant")).toBe("secondary");
    expect(signOut.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(classesOf(button)).toEqual(expect.arrayContaining(["w-full", "md:w-auto"]));
    const meta = document.getElementById(button.getAttribute("aria-describedby") ?? "");
    expect(meta?.textContent).toBe("Removes every analysis, result, key frame and swing clip.");
    expect(classesOf(meta!)).toEqual(expect.arrayContaining(["type-meta", "text-ink-2"]));
    expect(container.querySelector("[data-variant='primary']")).toBeNull();
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it.each([
    [0, 0, "This removes 0 analyses with their results and key frames, and 0 swing clips."],
    [1, 1, "This removes 1 analysis with their results and key frames, and 1 swing clip."],
    [2, 3, "This removes 2 analyses with their results and key frames, and 3 swing clips."],
  ])("opens the sheet with the counts from /api/me (%i, %i)", async (analyses, clips, line) => {
    me = { ...me, analyses_count: analyses, clips_count: clips };
    const { dialog } = await openSheet();
    expect(dialog.textContent).toContain(
      `${line} It cannot be undone, and you will not be able to sign in again.`,
    );
    const confirm = confirmButton();
    const keep = keepButton();
    expect(confirm.getAttribute("data-variant")).toBe("dark");
    expect(keep.getAttribute("data-variant")).toBe("secondary");
    expect(confirm.compareDocumentPosition(keep) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(confirm.parentElement?.getAttribute("data-slot")).toBe("sheet-actions");
    expect(dialog.querySelector("[data-variant='primary']")).toBeNull();
  });

  it("focuses the title on open, then Tab goes Delete everything → Keep my account", async () => {
    const { user } = await openSheet();
    const title = screen.getByRole("heading", { name: "Delete your account?" });
    await waitFor(() => expect(document.activeElement).toBe(title));
    await user.tab();
    expect(document.activeElement).toBe(confirmButton());
    await user.tab();
    expect(document.activeElement).toBe(keepButton());
  });

  it("Keep my account closes the sheet and returns focus to Delete account", async () => {
    const { user } = await openSheet();
    await user.click(keepButton());
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(deleteButton()));
    expect(deleteCalls()).toHaveLength(0);
  });

  it("Esc closes the sheet and returns focus to Delete account", async () => {
    const { user } = await openSheet();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(deleteButton()));
  });

  it("while in flight both actions are disabled and Esc does not close; on 204 leaves for / then clears the cache", async () => {
    let finish: (r: Response) => void = () => {};
    deleteReply = () => new Promise<Response>((resolve) => (finish = resolve));
    const { user, dialog, client, clear, unmount } = await openSheet();
    await user.click(confirmButton());
    await waitFor(() => expect(confirmButton().hasAttribute("disabled")).toBe(true));
    expect(keepButton().hasAttribute("disabled")).toBe(true);
    expect(dialog.getAttribute("aria-busy")).toBe("true");
    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog", { name: "Delete your account?" })).toBeTruthy();

    const [, init] = deleteCalls()[0];
    expect(init.headers["X-Requested-With"]).toBe("aicoach");
    expect(init.credentials).toBe("same-origin");

    finish(new Response(null, { status: 204 }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
    expect(push).not.toHaveBeenCalled();
    // Still mounted: the cache stays, so /api/me does not refetch into /signin?next=… first.
    expect(clear).not.toHaveBeenCalled();
    expect(confirmButton().hasAttribute("disabled")).toBe(true);
    unmount();
    expect(clear).toHaveBeenCalled();
    expect(client.getQueryData(queryKeys.me)).toBeUndefined();
    expect(unauthorized).not.toHaveBeenCalled();
    expect(deleteCalls()).toHaveLength(1);
  });

  it.each([
    ["a network error", () => new TypeError("Failed to fetch")],
    ["a 500", () => envelope("internal_error", 500)],
    ["a 403", () => envelope("csrf_header_missing", 403)],
  ])("on %s keeps the sheet open with the failure line and enabled actions", async (_, reply) => {
    deleteReply = reply;
    const { user, dialog, clear, unmount } = await openSheet();
    await user.click(confirmButton());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Couldn't delete. Nothing was removed. Try again.");
    expect(dialog.contains(alert)).toBe(true);
    // Under the actions.
    expect(keepButton().compareDocumentPosition(alert) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(confirmButton().hasAttribute("disabled")).toBe(false);
    expect(keepButton().hasAttribute("disabled")).toBe(false);
    expect(replace).not.toHaveBeenCalled();
    unmount();
    expect(clear).not.toHaveBeenCalled();
  });

  it("clears the failure line on retry, and when the sheet is closed and reopened", async () => {
    deleteReply = () => envelope("internal_error", 500);
    const { user } = await openSheet();
    await user.click(confirmButton());
    await screen.findByRole("alert");

    let finish: (r: Response) => void = () => {};
    deleteReply = () => new Promise<Response>((resolve) => (finish = resolve));
    await user.click(confirmButton());
    await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
    finish(envelope("internal_error", 500));
    await screen.findByRole("alert");

    await user.click(keepButton());
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await user.click(deleteButton());
    await screen.findByRole("dialog", { name: "Delete your account?" });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("a signed-out 401 runs the app's sign-in redirect, with no failure line", async () => {
    deleteReply = () => envelope("session_invalid", 401);
    const { user } = await openSheet();
    await user.click(confirmButton());
    await waitFor(() => expect(unauthorized).toHaveBeenCalled());
    expect(screen.queryByRole("alert")).toBeNull();
    await waitFor(() => expect(confirmButton().hasAttribute("disabled")).toBe(true));
    expect(keepButton().hasAttribute("disabled")).toBe(true);
    expect(replace).not.toHaveBeenCalled();
  });

  it.each(["queued", "running"])("stays enabled while an analysis is %s, and the sheet opens and deletes", async (status) => {
    analysesRows = [
      {
        analysis_id: "a-1",
        clip_id: "c-1",
        created_at: "2026-11-09T10:00:00Z",
        status,
        main_finding_label: null,
        band: null,
      },
    ];
    me = { ...me, analyses_count: 1, clips_count: 1 };
    const user = userEvent.setup();
    renderPage();
    await screen.findByText("rory@example.com");
    await screen.findByText(/Analysing…/);
    const button = deleteButton();
    expect(button.hasAttribute("disabled")).toBe(false);
    expect(button.hasAttribute("aria-disabled")).toBe(false);
    await user.click(button);
    await screen.findByRole("dialog", { name: "Delete your account?" });
    await user.click(confirmButton());
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/"));
    expect(deleteCalls()).toHaveLength(1);
  });

  it("refetches /api/me on open and shows the new counts", async () => {
    me = { ...me, analyses_count: 1, clips_count: 1 };
    const user = userEvent.setup();
    renderPage();
    await screen.findByText("rory@example.com");
    expect(meGets()).toHaveLength(1);
    // Another tab sent two more clips since the page loaded.
    me = { ...me, analyses_count: 3, clips_count: 3 };
    await user.click(deleteButton());
    const dialog = await screen.findByRole("dialog", { name: "Delete your account?" });
    await waitFor(() =>
      expect(dialog.textContent).toContain(
        "This removes 3 analyses with their results and key frames, and 3 swing clips.",
      ),
    );
    expect(meGets()).toHaveLength(2);
  });
});
