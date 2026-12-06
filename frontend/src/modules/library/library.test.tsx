import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type LibraryOut, type LibraryRow, queryKeys, setUnauthorizedHandler } from "@/shared/api";

import { LibraryPage, useLibrary } from ".";
import { LIBRARY_POLL_MS, libraryPollInterval } from "./useLibrary";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  usePathname: () => "/library",
}));

const CREATED = "2026-11-11T12:00:00Z";
const DATE = "11 Nov 2026";

function row(overrides: Partial<LibraryRow>): LibraryRow {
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

const ROWS: LibraryRow[] = [
  row({}),
  row({ row_id: "c-2", clip_id: "c-2", analysis_id: "a-2", state: "rejection", main_finding_label: "Cannot analyse", band: null, thumbnail_url: "/api/clips/c-2/thumb" }),
  row({ row_id: "c-3", clip_id: "c-3", analysis_id: "a-3", state: "analysing", main_finding_label: null, band: null, playback_state: "pending", thumbnail_url: null }),
  row({ row_id: "c-4", clip_id: "c-4", analysis_id: "a-4", state: "failed", main_finding_label: null, band: null, thumbnail_url: "/api/clips/c-4/thumb" }),
  row({ row_id: "c-5", clip_id: "c-5", analysis_id: null, state: "analysis_deleted", main_finding_label: null, band: null, thumbnail_url: "/api/clips/c-5/thumb" }),
  row({ row_id: "a-6", clip_id: null, analysis_id: "a-6", state: "clip_deleted", main_finding_label: "Loss of posture", band: "medium", playback_state: null, thumbnail_url: null }),
  row({ row_id: "c-7", clip_id: "c-7", analysis_id: "a-7", state: "result", main_finding_label: "No verified fault found", band: null, playback_state: "pending", thumbnail_url: null }),
  row({ row_id: "c-8", clip_id: "c-8", analysis_id: "a-8", state: "failed", main_finding_label: null, band: null, playback_state: "failed", thumbnail_url: null }),
];

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

let reply: () => Response | Promise<Response> | Error;
let fetchMock: ReturnType<typeof vi.fn>;
const clipCalls = () => fetchMock.mock.calls.filter(([url]) => url === "/api/clips").length;

beforeEach(() => {
  setUnauthorizedHandler(vi.fn());
  reply = () => json({ rows: ROWS, count: 6, limit: 50 } satisfies LibraryOut);
  fetchMock = vi.fn(async (url: string) => {
    if (url !== "/api/clips") throw new Error(`unexpected ${url}`);
    const settled = await reply();
    if (settled instanceof Error) throw settled;
    return settled;
  });
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  setUnauthorizedHandler(null);
});

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return {
    client,
    ...render(
      <QueryClientProvider client={client}>
        <LibraryPage />
      </QueryClientProvider>,
    ),
  };
}

const rowLink = (container: HTMLElement, state: string) =>
  container.querySelector<HTMLAnchorElement>(`[data-slot='library-row'][data-state='${state}']`)!;
const tile = (link: Element) => link.querySelector("[data-slot='library-tile']")!;

describe("LibraryPage", () => {
  it("shows the title, the meta and one link row per row, newest first as served", async () => {
    const { container } = renderPage();
    expect(screen.getByRole("heading", { level: 1, name: "Swing library" })).toBeTruthy();
    await screen.findAllByText(DATE);
    expect(screen.getByText("8 swings · only you can see them")).toBeTruthy();
    const links = container.querySelectorAll("[data-slot='library-row']");
    expect([...links].map((l) => l.getAttribute("href"))).toEqual([
      "/library/c-1", "/library/c-2", "/library/c-3", "/library/c-4", "/library/c-5", "/swing/a-6", "/library/c-7", "/library/c-8",
    ]);
    for (const link of links) {
      // One target per row: the card with a chevron, at least 44px (min-h-14 = 56px).
      expect(link.tagName).toBe("A");
      expect(link.className).toContain("min-h-14");
      // The card (border) holds the link and, beside it, the trash button (Story 5.5).
      expect(link.closest("[data-slot='library-card']")!.className).toContain("border-hairline");
      expect(link.querySelector("svg.lucide-chevron-right")).toBeTruthy();
      expect(tile(link).className).toContain("46px");
      expect(link.querySelector("button, video")).toBeNull();
    }
  });

  it("result: the thumbnail, the date, the label and the confidence band", async () => {
    const { container } = renderPage();
    await screen.findAllByText(DATE);
    const link = rowLink(container, "result");
    expect(tile(link).getAttribute("data-tile")).toBe("thumbnail");
    expect(link.querySelector("img")!.getAttribute("src")).toBe("/api/clips/c-1/thumb");
    expect(link.querySelector("img")!.getAttribute("alt")).toBe("");
    expect(within(link).getByText(DATE)).toBeTruthy();
    expect(within(link).getByText("Early extension")).toBeTruthy();
    expect(within(link).getByText("confidence: high")).toBeTruthy();
  });

  it("a no-fault result shows the label without a band", async () => {
    const { container } = renderPage();
    await screen.findAllByText(DATE);
    const link = container.querySelector("[href='/library/c-7']")!;
    expect(within(link as HTMLElement).getByText("No verified fault found")).toBeTruthy();
    expect(link.querySelector("[data-slot='confidence-band']")).toBeNull();
  });

  it("rejection: a dashed 'no thumbnail' tile and 'Cannot analyse'", async () => {
    const { container } = renderPage();
    await screen.findAllByText(DATE);
    const link = rowLink(container, "rejection");
    expect(tile(link).getAttribute("data-tile")).toBe("no-thumbnail");
    expect(tile(link).querySelector("[data-slot='placeholder']")).toBeTruthy();
    expect(link.querySelector("img")).toBeNull();
    expect(within(link).getByText("No thumbnail").className).toContain("sr-only");
    expect(within(link).getByText("Cannot analyse")).toBeTruthy();
  });

  it("analysing, failed and analysis deleted map to their copy", async () => {
    const { container } = renderPage();
    await screen.findAllByText(DATE);
    expect(within(rowLink(container, "analysing")).getByText("Analysing…")).toBeTruthy();
    expect(within(rowLink(container, "analysing")).queryByText("Preparing playback…")).toBeNull();
    expect(within(rowLink(container, "failed")).getByText("Not analysed")).toBeTruthy();
    expect(within(rowLink(container, "analysis_deleted")).getByText("Analysis deleted")).toBeTruthy();
  });

  it("clip deleted: a dashed tile, 'date · main finding', meta 'clip deleted', no play control", async () => {
    const { container } = renderPage();
    await screen.findAllByText(DATE);
    const link = rowLink(container, "clip_deleted");
    expect(link.getAttribute("href")).toBe("/swing/a-6");
    expect(tile(link).getAttribute("data-tile")).toBe("clip-deleted");
    expect(link.querySelector("img, video")).toBeNull();
    expect(within(link).getByText(`${DATE} · Loss of posture`)).toBeTruthy();
    expect(within(link).getByText("clip deleted")).toBeTruthy();
  });

  it("pending playback: a dashed tile and 'Preparing playback…'", async () => {
    const { container } = renderPage();
    await screen.findAllByText(DATE);
    const link = container.querySelector<HTMLElement>("[href='/library/c-7']")!;
    expect(tile(link).getAttribute("data-tile")).toBe("pending");
    expect(link.querySelector("img")).toBeNull();
    expect(within(link).getByText("Preparing playback…")).toBeTruthy();
    expect(tile(rowLink(container, "analysing")).getAttribute("data-tile")).toBe("pending");
  });

  it("no thumbnail file: a plain dashed tile and no image", async () => {
    const { container } = renderPage();
    await screen.findAllByText(DATE);
    const link = container.querySelector<HTMLElement>("[href='/library/c-8']")!;
    expect(tile(link).getAttribute("data-tile")).toBe("empty");
    expect(tile(link).querySelector("[data-slot='placeholder']")).toBeTruthy();
    expect(link.querySelector("img")).toBeNull();
    expect(within(link).getByText("Not analysed")).toBeTruthy();
  });

  it("rows are keyboard links to their target", async () => {
    const user = userEvent.setup();
    const { container } = renderPage();
    await screen.findAllByText(DATE);
    await user.tab();
    expect(document.activeElement).toBe(container.querySelector("[href='/library/c-1']"));
  });

  it("loading: dashed placeholders in the row layout, never a spinner", () => {
    reply = () => new Promise<Response>(() => {});
    const { container } = renderPage();
    const loading = container.querySelector("[data-slot='library-loading']")!;
    expect(loading.getAttribute("aria-busy")).toBe("true");
    expect(loading.querySelectorAll("[data-slot='placeholder']").length).toBeGreaterThanOrEqual(3);
    expect(container.querySelector("[role='progressbar'], .animate-spin")).toBeNull();
    expect(container.textContent).not.toMatch(/swings ·/);
  });

  it("a failed load shows the inline retry line and retries", async () => {
    reply = () => json({ error: { code: "internal_error", message: "x" } }, 500);
    renderPage();
    expect(await screen.findByText("Couldn't load this. Try again.")).toBeTruthy();
    reply = () => json({ rows: ROWS, count: 6, limit: 50 });
    await userEvent.setup().click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findAllByText(DATE)).toBeTruthy();
  });

  it("empty: the empty line and a 'New swing' link, no meta", async () => {
    reply = () => json({ rows: [], count: 0, limit: 50 });
    const { container } = renderPage();
    expect(await screen.findByText("No swings yet. Every clip you send lands here.")).toBeTruthy();
    expect(screen.getByRole("link", { name: "New swing" }).getAttribute("href")).toBe("/swing/new");
    expect(container.textContent).not.toMatch(/only you can see them/);
  });

  it("has no keep-it control and no such word: every clip is kept", async () => {
    const { container } = renderPage();
    await screen.findAllByText(DATE);
    expect(container.textContent).not.toMatch(/saved?\b/i);
    // The only buttons are the rows' trash buttons: "Delete clip" on clip rows (Story 5.5),
    // "Delete analysis" on clip-deleted rows (Story 5.6).
    const buttons = screen.getAllByRole("button");
    expect(buttons.map((b) => b.getAttribute("aria-label"))).toEqual(
      ROWS.map((r) => (r.clip_id !== null ? "Delete clip" : "Delete analysis")),
    );
  });

  it("'1 swing' in the singular", async () => {
    reply = () => json({ rows: [row({})], count: 1, limit: 50 });
    renderPage();
    expect(await screen.findByText("1 swing · only you can see them")).toBeTruthy();
  });
});

describe("useLibrary polling", () => {
  it("polls about every 2 s only while a row is analysing or its playback is pending", () => {
    const out = (rows: LibraryRow[]): LibraryOut => ({ rows, count: rows.length, limit: 50 });
    expect(libraryPollInterval(undefined)).toBe(false);
    expect(libraryPollInterval(out([row({})]))).toBe(false);
    expect(libraryPollInterval(out([row({}), row({ state: "analysing" })]))).toBe(LIBRARY_POLL_MS);
    expect(libraryPollInterval(out([row({ playback_state: "pending" })]))).toBe(2000);
    expect(libraryPollInterval(out([row({ state: "clip_deleted", playback_state: null })]))).toBe(false);
  });

  it("refetches while analysing and stops once nothing is in progress", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    let current: LibraryRow[] = [row({ state: "analysing", playback_state: "pending", main_finding_label: null, band: null })];
    reply = () => json({ rows: current, count: 1, limit: 50 });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    function Probe() {
      const q = useLibrary();
      return <p>{q.data?.rows[0]?.state ?? "none"}</p>;
    }
    render(
      <QueryClientProvider client={client}>
        <Probe />
      </QueryClientProvider>,
    );
    await screen.findByText("analysing");
    expect(clipCalls()).toBe(1);
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    expect(clipCalls()).toBe(2);
    current = [row({})];
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    await screen.findByText("result");
    const settled = clipCalls();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(10000);
    });
    expect(clipCalls()).toBe(settled);
    expect(client.getQueryData(queryKeys.clips)).toBeTruthy();
  });
});

describe("Delete a clip-deleted row's analysis (Story 5.6)", () => {
  const SHEET = "Delete this analysis?";
  let rows: LibraryRow[];
  let deleteReply: () => Response | Promise<Response> | Error;
  const deleteCalls = () =>
    fetchMock.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === "DELETE");

  beforeEach(() => {
    rows = ROWS;
    deleteReply = () => new Response(null, { status: 204 });
    fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
      let settled: Response | Error;
      if (init?.method === "DELETE") settled = await deleteReply();
      else if (url === "/api/clips") settled = json({ rows, count: rows.filter((r) => r.clip_id !== null).length, limit: 50 });
      else if (url === "/api/me") settled = json({ email: "rory@example.com", analyses_count: 0, clips_count: 0 });
      else if (url === "/api/analyses") settled = json({ rows: [] });
      else settled = new Error(`unexpected ${url}`);
      if (settled instanceof Error) throw settled;
      return settled;
    });
    vi.stubGlobal("fetch", fetchMock);
  });

  async function openAnalysisSheet() {
    const user = userEvent.setup();
    const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
    const invalidate = vi.spyOn(client, "invalidateQueries");
    const view = render(
      <QueryClientProvider client={client}>
        <LibraryPage />
      </QueryClientProvider>,
    );
    await screen.findAllByText(DATE);
    const card = view.container.querySelector("[href='/swing/a-6']")!.closest<HTMLElement>("[data-slot='library-card']")!;
    const opener = within(card).getByRole("button", { name: "Delete analysis" });
    await user.click(opener);
    const dialog = await screen.findByRole("dialog", { name: SHEET });
    return { user, opener, dialog, invalidate, ...view };
  }

  it("the trash opens the shared delete-analysis sheet (not the clip sheet)", async () => {
    const { dialog } = await openAnalysisSheet();
    expect(within(dialog).getByText("Its result and key frames are removed. The swing clip stays in your swing library.")).toBeTruthy();
    expect(within(dialog).getAllByRole("button").map((b) => b.textContent)).toEqual(["Delete analysis", "Cancel"]);
    expect(screen.queryByRole("dialog", { name: "Delete this clip?" })).toBeNull();
  });

  it("confirm sends DELETE /api/analyses/{id} with the CSRF header; the row leaves the list", async () => {
    const { user, dialog, container, invalidate } = await openAnalysisSheet();
    rows = ROWS.filter((r) => r.row_id !== "a-6");
    await user.click(within(dialog).getByRole("button", { name: "Delete analysis" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    const [url, init] = deleteCalls()[0] as [string, RequestInit];
    expect(url).toBe("/api/analyses/a-6");
    expect((init.headers as Record<string, string>)["X-Requested-With"]).toBe("aicoach");
    expect(container.querySelector("[href='/swing/a-6']")).toBeNull();
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.analyses });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.clips });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.me });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.analysis("a-6") });
    // The row went: focus falls to the page heading, not <body>.
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole("heading", { level: 1, name: "Swing library" })));
  });

  it("a 500 keeps the sheet open with the failure line; a retry succeeds", async () => {
    deleteReply = () => json({ error: { code: "internal_error", message: "x" } }, 500);
    const { user, dialog } = await openAnalysisSheet();
    await user.click(within(dialog).getByRole("button", { name: "Delete analysis" }));
    expect((await within(dialog).findByRole("alert")).textContent).toContain("Couldn't delete. Nothing was removed. Try again.");

    deleteReply = () => new Response(null, { status: 204 });
    rows = ROWS.filter((r) => r.row_id !== "a-6");
    await user.click(within(dialog).getByRole("button", { name: "Delete analysis" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(deleteCalls()).toHaveLength(2);
  });
});
