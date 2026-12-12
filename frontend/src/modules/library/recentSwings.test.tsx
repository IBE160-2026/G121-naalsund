// Story 5.3: the rail's recent swings, composed into the shell the way `src/app/(app)/` does it.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type LibraryOut, type LibraryRow, setUnauthorizedHandler } from "@/shared/api";
import { AppShell } from "@/shared/layout";

import { RecentSwings, useNewestThreadHref } from ".";
import { railDate } from "./RecentSwings";

let pathname = "/swing/new";
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  usePathname: () => pathname,
}));

const TODAY = new Date().toISOString();
const ME = { email: "rory@example.com", analyses_count: 1, clips_count: 1 };

function row(overrides: Partial<LibraryRow>): LibraryRow {
  return {
    row_id: "c-1",
    clip_id: "c-1",
    analysis_id: "a-1",
    created_at: TODAY,
    state: "result",
    main_finding_label: "Early extension",
    band: "high",
    playback_state: "ready",
    thumbnail_url: "/api/clips/c-1/thumb",
    ...overrides,
  };
}

const n = (i: number, overrides: Partial<LibraryRow> = {}) =>
  row({ row_id: `c-${i}`, clip_id: `c-${i}`, analysis_id: `a-${i}`, thumbnail_url: `/api/clips/c-${i}/thumb`, ...overrides });

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

let rows: LibraryRow[];
let clipsReply: () => Response | Promise<Response>;
let meReply: () => Response | Promise<Response>;
let fetchMock: ReturnType<typeof vi.fn>;
const clipCalls = () => fetchMock.mock.calls.filter(([url]) => url === "/api/clips").length;

beforeEach(() => {
  pathname = "/swing/new";
  setUnauthorizedHandler(vi.fn());
  rows = [n(1)];
  clipsReply = () => json({ rows, count: rows.length, limit: 50 } satisfies LibraryOut);
  meReply = () => json(ME);
  fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/me") return meReply();
    if (url === "/api/clips") return clipsReply();
    if (url === "/api/config") return json({ mock_mode: false, consent: { version: "v", text: "t" } });
    throw new Error(`unexpected ${url}`);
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

/** The `(app)` composition: the slot and the newest thread as the wordmark target. */
function Shell() {
  const home = useNewestThreadHref();
  return (
    <AppShell recentSwings={<RecentSwings />} homeHref={home ?? undefined} topBarRight={null} evidence={null}>
      <p>page</p>
    </AppShell>
  );
}

function renderShell() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const tree = () => (
    <QueryClientProvider client={client}>
      <Shell />
    </QueryClientProvider>
  );
  return { client, tree, ...render(tree()) };
}

const rail = (container: HTMLElement) => container.querySelector<HTMLElement>("[data-slot='rail']")!;
const railRows = (container: HTMLElement) =>
  Array.from(rail(container).querySelectorAll<HTMLAnchorElement>("[data-slot='rail-swing-row']"));
const railWordmark = (container: HTMLElement) =>
  rail(container).querySelector("a[aria-label='AIcoach']")!.getAttribute("href");
const topBarWordmark = (container: HTMLElement) =>
  container.querySelector("[data-slot='top-bar'] a[aria-label='AIcoach']")!.getAttribute("href");
const tile = (link: Element) => link.querySelector("[data-slot='rail-swing-tile']")!;

async function loaded(container: HTMLElement) {
  await waitFor(() => expect(railRows(container).length).toBeGreaterThan(0));
}

describe("RecentSwings in the rail", () => {
  it("empty: no Swings heading, New swing is the only action, the wordmark opens /swing/new", async () => {
    rows = [];
    const { container } = renderShell();
    await waitFor(() => expect(clipCalls()).toBe(1));
    await new Promise((r) => setTimeout(r, 20));
    const nav = within(rail(container)).getByRole("navigation", { name: "Main" });
    expect(within(nav).queryByText("Swings")).toBeNull();
    expect(within(nav).queryByRole("heading")).toBeNull();
    expect(railRows(container)).toHaveLength(0);
    expect(railWordmark(container)).toBe("/swing/new");
    expect(topBarWordmark(container)).toBe("/swing/new");
  });

  it("lists the first five rows that have an analysis, in server order; analysis_deleted is left out", async () => {
    rows = [n(1), row({ row_id: "c-x", clip_id: "c-x", analysis_id: null, state: "analysis_deleted" }), n(2), n(3), n(4), n(5), n(6), n(7)];
    const { container } = renderShell();
    await loaded(container);
    const nav = within(rail(container)).getByRole("navigation", { name: "Main" });
    const heading = within(nav).getByRole("heading", { level: 2, name: "Swings" });
    expect(heading.className).toContain("type-label-sm");
    expect(heading.className).toContain("text-ink-2");
    expect(railRows(container).map((l) => l.getAttribute("href"))).toEqual([
      "/swing/a-1", "/swing/a-2", "/swing/a-3", "/swing/a-4", "/swing/a-5",
    ]); // prettier-ignore
    for (const link of railRows(container)) {
      expect(link.tagName).toBe("A");
      expect(link.className).toContain("min-h-[60px]");
      expect(link.className).toContain("rounded-sm");
      expect(link.querySelector("button, video")).toBeNull();
      expect(tile(link).className).toEqual(expect.stringContaining("w-[38px]"));
    }
    // Between New swing and the page links.
    const order = Array.from(nav.querySelectorAll("a")).map((a) => a.textContent);
    expect(order.indexOf("New swing")).toBe(1);
    expect(order.indexOf("Swing library")).toBe(7);
  });

  it("result: a 38px thumbnail, the date as title and 'label · band' as meta", async () => {
    rows = [n(1), n(2, { main_finding_label: "No verified fault found", band: null }), n(3, { band: null }), n(4, { main_finding_label: null, band: null })];
    const { container } = renderShell();
    await loaded(container);
    const [first, noFault, noBand, noLabel] = railRows(container);
    expect(tile(first).getAttribute("data-tile")).toBe("thumbnail");
    expect(first.querySelector("img")!.getAttribute("src")).toBe("/api/clips/c-1/thumb");
    expect(first.querySelector("img")!.getAttribute("alt")).toBe("");
    expect(first.textContent).toBe("todayEarly extension · high");
    expect(within(first).getByText("today").className).toContain("type-row-title");
    expect(within(first).getByText("Early extension · high").className).toContain("type-meta");
    expect(noFault.textContent).toBe("todayNo verified fault found");
    expect(noBand.textContent).toBe("todayEarly extension");
    expect(noLabel.textContent).toBe("today");
  });

  it("rejection: a dashed 3 3 tile with × and 'Cannot analyse'", async () => {
    rows = [n(1, { state: "rejection", main_finding_label: "Cannot analyse", band: null })];
    const { container } = renderShell();
    await loaded(container);
    const [link] = railRows(container);
    expect(tile(link).getAttribute("data-tile")).toBe("rejection");
    expect(tile(link).querySelector("rect")!.getAttribute("stroke-dasharray")).toBe("3 3");
    expect(tile(link).querySelector("svg.lucide-x")).toBeTruthy();
    expect(link.querySelector("img")).toBeNull();
    expect(within(link).getByText("Cannot analyse")).toBeTruthy();
  });

  it("failed: a dashed tile and 'Not analysed'; clip deleted: dashed tile and the label", async () => {
    rows = [
      n(1, { state: "failed", main_finding_label: null, band: null }),
      row({ row_id: "a-2", clip_id: null, analysis_id: "a-2", state: "clip_deleted", main_finding_label: "Loss of posture", band: "medium", playback_state: null, thumbnail_url: null }),
      row({ row_id: "a-3", clip_id: null, analysis_id: "a-3", state: "clip_deleted", main_finding_label: null, band: null, playback_state: null, thumbnail_url: null }),
    ];
    const { container } = renderShell();
    await loaded(container);
    const [failed, deleted, deletedNoLabel] = railRows(container);
    expect(tile(failed).getAttribute("data-tile")).toBe("dashed");
    expect(tile(failed).querySelector("[data-slot='placeholder']")).toBeTruthy();
    expect(failed.querySelector("img")).toBeNull();
    expect(within(failed).getByText("Not analysed")).toBeTruthy();
    expect(deleted.getAttribute("href")).toBe("/swing/a-2");
    expect(tile(deleted).getAttribute("data-tile")).toBe("dashed");
    expect(deleted.textContent).toBe("todayLoss of posture · medium");
    expect(deletedNoLabel.textContent).toBe("today");
  });

  it("a result with pending playback shows the dashed tile and keeps polling", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    rows = [n(1, { playback_state: "pending" })];
    const { container } = renderShell();
    await loaded(container);
    const [link] = railRows(container);
    expect(tile(link).getAttribute("data-tile")).toBe("dashed");
    expect(link.querySelector("img")).toBeNull();
    const before = clipCalls();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    expect(clipCalls()).toBeGreaterThan(before);
  });

  it("a result with no thumbnail shows the dashed tile; a failed row with a label still says 'Not analysed'", async () => {
    rows = [n(1, { thumbnail_url: null }), n(2, { state: "failed", main_finding_label: "Early extension", band: "high" })];
    const { container } = renderShell();
    await loaded(container);
    const [noThumb, failed] = railRows(container);
    expect(tile(noThumb).getAttribute("data-tile")).toBe("dashed");
    expect(noThumb.querySelector("img")).toBeNull();
    expect(failed.textContent).toBe("todayNot analysed");
  });

  it("marks the current thread with aria-current and the card fill + hairline border", async () => {
    rows = [n(1), n(2)];
    pathname = "/swing/a-2";
    const { container } = renderShell();
    await loaded(container);
    const [other, active] = railRows(container);
    expect(active.getAttribute("aria-current")).toBe("page");
    expect(other.getAttribute("aria-current")).toBeNull();
    expect(active.className).toEqual(expect.stringContaining("aria-[current=page]:bg-card"));
    expect(active.className).toEqual(expect.stringContaining("aria-[current=page]:border-hairline"));
  });

  it("the wordmark (rail and top bar) opens the newest listed thread", async () => {
    rows = [row({ row_id: "c-0", analysis_id: null, state: "analysis_deleted" }), n(4), n(5)];
    const { container } = renderShell();
    await loaded(container);
    expect(railWordmark(container)).toBe("/swing/a-4");
    expect(topBarWordmark(container)).toBe("/swing/a-4");
  });

  it("analysing: 'Analysing…' on a dashed tile, polling about every 2 s until it settles", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    rows = [n(1, { state: "analysing", main_finding_label: null, band: null, playback_state: "pending", thumbnail_url: null })];
    const { container } = renderShell();
    await loaded(container);
    const [link] = railRows(container);
    expect(within(link).getByText("Analysing…")).toBeTruthy();
    expect(tile(link).getAttribute("data-tile")).toBe("dashed");
    const before = clipCalls();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    expect(clipCalls()).toBeGreaterThan(before);
    rows = [n(1)];
    await act(async () => {
      await vi.advanceTimersByTimeAsync(2000);
    });
    await waitFor(() => expect(within(railRows(container)[0]).getByText("Early extension · high")).toBeTruthy());
    const settled = clipCalls();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(6000);
    });
    expect(clipCalls()).toBe(settled);
  });

  it("only the listed rows drive polling: a busy sixth row does not", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    rows = [n(1), n(2), n(3), n(4), n(5), n(6, { state: "analysing" })];
    const { container } = renderShell();
    await loaded(container);
    const settled = clipCalls();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(6000);
    });
    expect(clipCalls()).toBe(settled);
  });

  it("refetches once when the path changes", async () => {
    const { container, rerender, tree } = renderShell();
    await loaded(container);
    const before = clipCalls();
    rows = [n(2, { state: "analysing", main_finding_label: null, band: null }), n(1)];
    pathname = "/swing/a-2";
    rerender(tree());
    await waitFor(() => expect(railRows(container)[0].getAttribute("href")).toBe("/swing/a-2"));
    expect(clipCalls()).toBe(before + 1);
    expect(railRows(container)[0].getAttribute("aria-current")).toBe("page");
    expect(within(railRows(container)[0]).getByText("Analysing…")).toBeTruthy();
  });

  it("sends no /api/clips request before /api/me answers", async () => {
    let answer!: (r: Response) => void;
    meReply = () => new Promise<Response>((resolve) => (answer = resolve));
    const { container } = renderShell();
    await waitFor(() => expect(fetchMock.mock.calls.some(([url]) => url === "/api/me")).toBe(true));
    await new Promise((r) => setTimeout(r, 20));
    expect(clipCalls()).toBe(0);
    await act(async () => answer(json(ME)));
    await loaded(container);
    expect(clipCalls()).toBe(1);
  });

  it("renders nothing while loading or when the load fails", async () => {
    clipsReply = () => json({ error: { code: "internal_error", message: "x" } }, 500);
    const { container } = renderShell();
    await waitFor(() => expect(clipCalls()).toBe(1));
    await new Promise((r) => setTimeout(r, 20));
    expect(rail(container).querySelector("[data-slot='recent-swings']")).toBeNull();
    expect(within(rail(container)).getByRole("link", { name: "Account" })).toBeTruthy();
    expect(container.querySelector("[role='progressbar'], .animate-spin")).toBeNull();
  });

  it("in the menu sheet: activating a row calls onNavigate and closes the sheet", async () => {
    rows = [n(1), n(2)];
    const user = userEvent.setup();
    const { container } = renderShell();
    await loaded(container);
    await user.click(screen.getByRole("button", { name: "Menu" }));
    const sheet = await screen.findByRole("dialog", { name: "Menu" });
    expect(within(sheet).getByRole("heading", { level: 2, name: "Swings" })).toBeTruthy();
    const link = within(sheet).getAllByRole("link").find((l) => l.getAttribute("href") === "/swing/a-2")!;
    link.addEventListener("click", (e) => e.preventDefault());
    await user.click(link);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });
});

describe("railDate", () => {
  const now = new Date(2026, 11, 6, 15, 0);
  it.each([
    [new Date(2026, 11, 6, 0, 5), "today"],
    [new Date(2026, 11, 5, 23, 59), "5 Dec"],
    [new Date(2026, 10, 11, 9, 0), "11 Nov"],
    [new Date(2025, 10, 11, 9, 0), "11 Nov 2025"],
    [new Date(2025, 11, 6, 9, 0), "6 Dec 2025"],
  ])("%s → %s", (date, expected) => {
    expect(railDate(date.toISOString(), now)).toBe(expected);
  });
});
