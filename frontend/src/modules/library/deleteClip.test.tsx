import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type LibraryOut, type LibraryRow, queryKeys, setUnauthorizedHandler } from "@/shared/api";

import { ClipDetail, LibraryPage } from ".";

const replace = vi.fn();
const notFound = vi.fn();
vi.mock("next/navigation", () => ({
  notFound: () => notFound(),
  useRouter: () => ({ replace, push: vi.fn() }),
  usePathname: () => "/library",
}));

const CREATED = "2026-11-11T12:00:00Z";
const DATE = "11 Nov 2026";
const FAILED_LINE = "Couldn't delete. Nothing was removed. Try again.";
const HINT = "You can delete this once the analysis has finished.";
const TITLE = "Delete this clip?";

function row(overrides: Partial<LibraryRow> = {}): LibraryRow {
  return {
    row_id: "c-1",
    clip_id: "c-1",
    analysis_id: "a-1",
    created_at: CREATED,
    state: "result",
    main_finding_label: "Early extension",
    band: "high",
    playback_state: "ready",
    thumbnail_url: "/api/clips/c-1/thumb",
    ...overrides,
  };
}

const RESULT = row();
const NO_ANALYSIS = row({ row_id: "c-5", clip_id: "c-5", analysis_id: null, state: "analysis_deleted", main_finding_label: null, band: null, thumbnail_url: "/api/clips/c-5/thumb" });
const ANALYSING = row({ row_id: "c-3", clip_id: "c-3", analysis_id: "a-3", state: "analysing", main_finding_label: null, band: null, playback_state: "pending", thumbnail_url: null });
const CLIP_DELETED = row({ row_id: "a-6", clip_id: null, analysis_id: "a-6", state: "clip_deleted", main_finding_label: "Loss of posture", band: "medium", playback_state: null, thumbnail_url: null });

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const envelope = (code: string, status: number) => json({ error: { code, message: `server ${code}` } }, status);
const library = (rows: LibraryRow[]): LibraryOut => ({ rows, count: rows.filter((r) => r.clip_id !== null).length, limit: 50 });

type Reply = Response | Error | Promise<Response>;
let rows: LibraryRow[];
let clipRow: LibraryRow;
let deleteReply: () => Reply;
let fetchMock: ReturnType<typeof vi.fn>;
const unauthorized = vi.fn();

const deleteCalls = () =>
  fetchMock.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === "DELETE");
const getCalls = (url: string) =>
  fetchMock.mock.calls.filter(([u, init]) => u === url && (init as RequestInit | undefined)?.method === "GET");

beforeEach(() => {
  replace.mockReset();
  notFound.mockReset();
  unauthorized.mockReset();
  setUnauthorizedHandler(unauthorized);
  rows = [RESULT, NO_ANALYSIS, ANALYSING, CLIP_DELETED];
  clipRow = RESULT;
  deleteReply = () => new Response(null, { status: 204 });
  fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    let reply: Reply;
    if (init?.method === "DELETE") reply = deleteReply();
    else if (url === "/api/clips") reply = json(library(rows));
    else if (url === "/api/me") reply = json({ email: "rory@example.com", analyses_count: 1, clips_count: 1 });
    else if (url === `/api/clips/${clipRow.clip_id}`) reply = json(clipRow);
    else reply = new Error(`unexpected ${url}`);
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

function renderWith(ui: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const invalidate = vi.spyOn(client, "invalidateQueries");
  const view = render(<QueryClientProvider client={client}>{ui}</QueryClientProvider>);
  return { client, invalidate, ...view };
}

const card = (container: HTMLElement, clipId: string) =>
  container.querySelector(`[href='/library/${clipId}']`)!.closest<HTMLElement>("[data-slot='library-card']")!;
const trash = (container: HTMLElement, clipId: string) =>
  within(card(container, clipId)).getByRole("button", { name: "Delete clip" });
const dialog = () => screen.getByRole("dialog", { name: TITLE });
const action = (name: string) => within(dialog()).getByRole("button", { name });

async function openListSheet(clipId = "c-1") {
  const user = userEvent.setup();
  const view = renderWith(<LibraryPage />);
  await screen.findAllByText(DATE);
  const opener = trash(view.container, clipId);
  await user.click(opener);
  await screen.findByRole("dialog", { name: TITLE });
  return { user, opener, ...view };
}

describe("Library rows: the trash button", () => {
  it("sits beside the row link in the same card, never inside the link; 44×44, ink-2", async () => {
    const { container } = renderWith(<LibraryPage />);
    await screen.findAllByText(DATE);
    const button = trash(container, "c-1");
    const link = container.querySelector("[href='/library/c-1']")!;
    expect(link.contains(button)).toBe(false);
    expect(button.parentElement!.contains(link)).toBe(true);
    expect(button.className).toContain("size-11");
    expect(button.className).toContain("text-ink-2");
    expect(button.querySelector("svg.lucide-trash-2")).toBeTruthy();
    expect(button.hasAttribute("aria-disabled")).toBe(false);
  });

  it("clip-deleted rows have a 'Delete analysis' trash instead (Story 5.6), never 'Delete clip'", async () => {
    const { container } = renderWith(<LibraryPage />);
    await screen.findAllByText(DATE);
    const deletedCard = container.querySelector("[href='/swing/a-6']")!.closest("[data-slot='library-card']")!;
    const buttons = within(deletedCard as HTMLElement).getAllByRole("button");
    expect(buttons.map((b) => b.getAttribute("aria-label"))).toEqual(["Delete analysis"]);
  });

  it("analysing: aria-disabled, focusable, described by the meta line, and opens no sheet", async () => {
    const user = userEvent.setup();
    const { container } = renderWith(<LibraryPage />);
    await screen.findAllByText(DATE);
    const button = trash(container, "c-3");
    expect(button.getAttribute("aria-disabled")).toBe("true");
    expect(button.hasAttribute("disabled")).toBe(false);
    const hint = document.getElementById(button.getAttribute("aria-describedby") ?? "");
    expect(hint?.textContent).toBe(HINT);
    button.focus();
    expect(document.activeElement).toBe(button);
    await user.click(button);
    await user.keyboard("{Enter}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(deleteCalls()).toHaveLength(0);
  });
});

describe("Delete clip sheet from the list", () => {
  it("with an analysis: two stacked dark actions, focus on the title, Esc closes back to the trash", async () => {
    const { user, opener } = await openListSheet();
    const keep = action("Delete clip, keep analysis");
    const both = action("Delete clip and analysis");
    expect(keep.getAttribute("data-variant")).toBe("dark");
    expect(both.getAttribute("data-variant")).toBe("dark");
    expect(keep.compareDocumentPosition(both) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(keep.parentElement?.getAttribute("data-slot")).toBe("sheet-actions");
    expect(within(dialog()).getAllByRole("button")).toHaveLength(2);
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole("heading", { name: TITLE })));

    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(opener));
    expect(deleteCalls()).toHaveLength(0);
  });

  it("without an analysis: one dark 'Delete clip' that keeps nothing to keep (keep_analysis=true)", async () => {
    const { user } = await openListSheet("c-5");
    const buttons = within(dialog()).getAllByRole("button");
    expect(buttons.map((b) => b.textContent)).toEqual(["Delete clip"]);
    expect(buttons[0].getAttribute("data-variant")).toBe("dark");
    rows = [RESULT, ANALYSING, CLIP_DELETED];
    await user.click(buttons[0]);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(deleteCalls()[0][0]).toBe("/api/clips/c-5?keep_analysis=true");
  });

  it("keep analysis: sends keep_analysis=true with the CSRF header; the row becomes 'clip deleted'", async () => {
    const { user, container, invalidate } = await openListSheet();
    rows = [{ ...CLIP_DELETED, row_id: "a-1", analysis_id: "a-1", main_finding_label: "Early extension" }, NO_ANALYSIS, ANALYSING, CLIP_DELETED];
    await user.click(action("Delete clip, keep analysis"));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    const [url, init] = deleteCalls()[0] as [string, RequestInit];
    expect(url).toBe("/api/clips/c-1?keep_analysis=true");
    expect((init.headers as Record<string, string>)["X-Requested-With"]).toBe("aicoach");
    expect(init.credentials).toBe("same-origin");
    expect(container.querySelector("[href='/library/c-1']")).toBeNull();
    const deletedRow = container.querySelector("[href='/swing/a-1']")!;
    expect(within(deletedRow as HTMLElement).getByText("clip deleted")).toBeTruthy();
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.clips });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.me });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.analyses });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.analysis("a-1") });
    // The trash went with the clip: focus falls to the page heading, not <body>.
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole("heading", { level: 1, name: "Swing library" })));
  });

  it("delete both: sends keep_analysis=false; the row leaves the list", async () => {
    const { user, container } = await openListSheet();
    rows = [NO_ANALYSIS, ANALYSING, CLIP_DELETED];
    await user.click(action("Delete clip and analysis"));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(deleteCalls()[0][0]).toBe("/api/clips/c-1?keep_analysis=false");
    expect(container.querySelector("[href='/library/c-1']")).toBeNull();
    expect(container.querySelector("[href='/swing/a-1']")).toBeNull();
    expect(deleteCalls()).toHaveLength(1);
  });

  it("while in flight: actions disabled, Esc does not close", async () => {
    let finish: (r: Response) => void = () => {};
    deleteReply = () => new Promise<Response>((resolve) => (finish = resolve));
    const { user } = await openListSheet();
    await user.click(action("Delete clip, keep analysis"));
    await waitFor(() => expect(action("Delete clip, keep analysis").hasAttribute("disabled")).toBe(true));
    expect(action("Delete clip and analysis").hasAttribute("disabled")).toBe(true);
    expect(dialog().getAttribute("aria-busy")).toBe("true");
    await user.keyboard("{Escape}");
    expect(dialog()).toBeTruthy();

    finish(new Response(null, { status: 204 }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it.each([
    ["a 500", () => envelope("internal_error", 500)],
    ["a network error", () => new TypeError("Failed to fetch")],
    ["a 409", () => envelope("analysis_in_progress", 409)],
  ])("on %s keeps the sheet open with the failure line; a retry succeeds", async (_, reply) => {
    deleteReply = reply;
    const { user } = await openListSheet();
    await user.click(action("Delete clip and analysis"));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(FAILED_LINE);
    expect(dialog().contains(alert)).toBe(true);
    expect(action("Delete clip and analysis").compareDocumentPosition(alert) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(action("Delete clip, keep analysis").hasAttribute("disabled")).toBe(false);
    expect(action("Delete clip and analysis").hasAttribute("disabled")).toBe(false);

    deleteReply = () => new Response(null, { status: 204 });
    rows = [NO_ANALYSIS, ANALYSING, CLIP_DELETED];
    await user.click(action("Delete clip and analysis"));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(deleteCalls()).toHaveLength(2);
    expect(unauthorized).not.toHaveBeenCalled();
  });

  it("reopening the sheet clears an old failure", async () => {
    deleteReply = () => envelope("internal_error", 500);
    const { user, opener } = await openListSheet();
    await user.click(action("Delete clip, keep analysis"));
    await screen.findByRole("alert");
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await user.click(opener);
    await screen.findByRole("dialog", { name: TITLE });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("a signed-out 401 runs the app's sign-in redirect, with no failure line", async () => {
    deleteReply = () => envelope("session_invalid", 401);
    const { user } = await openListSheet();
    await user.click(action("Delete clip, keep analysis"));
    await waitFor(() => expect(unauthorized).toHaveBeenCalled());
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("Delete clip from the clip detail", () => {
  const CLIP_URL = "/api/clips/c-1";

  async function openDetailSheet() {
    const user = userEvent.setup();
    const view = renderWith(<ClipDetail clipId="c-1" />);
    await screen.findByRole("heading", { level: 1, name: DATE });
    const opener = screen.getByRole("button", { name: "Delete clip" });
    await user.click(opener);
    await screen.findByRole("dialog", { name: TITLE });
    return { user, opener, ...view };
  }

  it("'Delete clip' is a secondary button after 'Open analysis'", async () => {
    renderWith(<ClipDetail clipId="c-1" />);
    await screen.findByRole("heading", { level: 1, name: DATE });
    const button = screen.getByRole("button", { name: "Delete clip" });
    expect(button.getAttribute("data-variant")).toBe("secondary");
    const open = screen.getByRole("link", { name: "Open analysis" });
    expect(open.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(button.hasAttribute("aria-disabled")).toBe(false);
  });

  it("shown without an analysis too, with a single 'Delete clip' in the sheet", async () => {
    clipRow = { ...NO_ANALYSIS, clip_id: "c-1", row_id: "c-1" };
    await openDetailSheet();
    expect(screen.queryByRole("link", { name: "Open analysis" })).toBeNull();
    expect(within(dialog()).getAllByRole("button").map((b) => b.textContent)).toEqual(["Delete clip"]);
  });

  it.each([
    ["Delete clip, keep analysis", "true"],
    ["Delete clip and analysis", "false"],
  ])("%s → keep_analysis=%s, then /library with no further clip fetch", async (name, keep) => {
    const { user, invalidate } = await openDetailSheet();
    const fetchesBefore = getCalls(CLIP_URL).length;
    await user.click(action(name));

    await waitFor(() => expect(replace).toHaveBeenCalledWith("/library"));
    expect(deleteCalls()[0][0]).toBe(`/api/clips/c-1?keep_analysis=${keep}`);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.clips });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.me });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.analyses });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.analysis("a-1") });
    // Give any stray refetch a chance: the clip is never fetched again (no not-found flash).
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(getCalls(CLIP_URL)).toHaveLength(fetchesBefore);
    expect(notFound).not.toHaveBeenCalled();
  });

  it("a failure keeps the sheet open with the failure line and does not navigate", async () => {
    deleteReply = () => envelope("analysis_in_progress", 409);
    const { user } = await openDetailSheet();
    await user.click(action("Delete clip and analysis"));
    expect((await screen.findByRole("alert")).textContent).toContain(FAILED_LINE);
    expect(replace).not.toHaveBeenCalled();
  });

  it("analysing: aria-disabled, focusable, described by the meta line, and opens no sheet", async () => {
    clipRow = { ...ANALYSING, clip_id: "c-1", row_id: "c-1" };
    const user = userEvent.setup();
    renderWith(<ClipDetail clipId="c-1" />);
    await screen.findByRole("heading", { level: 1, name: DATE });
    const button = screen.getByRole("button", { name: "Delete clip" });
    expect(button.getAttribute("aria-disabled")).toBe("true");
    expect(button.hasAttribute("disabled")).toBe(false);
    expect(document.getElementById(button.getAttribute("aria-describedby") ?? "")?.textContent).toBe(HINT);
    button.focus();
    expect(document.activeElement).toBe(button);
    await user.click(button);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(deleteCalls()).toHaveLength(0);
  });
});
