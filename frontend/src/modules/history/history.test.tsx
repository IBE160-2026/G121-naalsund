import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { type AnalysisListRow, setUnauthorizedHandler } from "@/shared/api";

import { HistoryPage } from ".";

const notFound = vi.fn();
vi.mock("next/navigation", () => ({
  notFound: () => notFound(),
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  usePathname: () => "/history",
}));

const YEAR = new Date().getFullYear();

function row(overrides: Partial<AnalysisListRow>): AnalysisListRow {
  return {
    analysis_id: "a-1",
    clip_id: "c-1",
    created_at: `${YEAR}-11-09T12:00:00Z`,
    status: "result",
    main_finding_label: "Early extension",
    band: "high",
    ...overrides,
  };
}

// Deliberately not in date order: the page must keep the API's order, never re-sort.
const FIRST_FROM_API = row({ analysis_id: "a-1", created_at: `${YEAR}-11-09T12:00:00Z` });
const SECOND_FROM_API = row({
  analysis_id: "a-2",
  clip_id: null,
  created_at: `${YEAR}-11-12T12:00:00Z`,
  main_finding_label: "Loss of posture",
  band: "medium",
});
const QUEUED = row({ analysis_id: "a-3", status: "queued", main_finding_label: null, band: null });
const REJECTION = row({ analysis_id: "a-4", status: "rejection", main_finding_label: "Cannot analyse", band: null });
const FAILED = row({ analysis_id: "a-5", status: "failed", main_finding_label: null, band: null });

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const envelope = (code: string, status: number) => json({ error: { code, message: `server ${code}` } }, status);

type Reply = Response | Promise<Response>;
let rows: AnalysisListRow[];
let configReply: () => Reply;
let analysesReply: () => Reply;
let fetchMock: ReturnType<typeof vi.fn>;
const config = (extra: Record<string, unknown>) => json({ mock_mode: true, chat_enabled: true, ...extra });
const analysesCalls = () => fetchMock.mock.calls.filter(([url]) => url === "/api/analyses").length;

beforeEach(() => {
  notFound.mockReset();
  setUnauthorizedHandler(vi.fn());
  rows = [FIRST_FROM_API, SECOND_FROM_API];
  configReply = () => config({ history_enabled: true });
  analysesReply = () => json({ rows });
  fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/config") return configReply();
    if (url === "/api/analyses") return analysesReply();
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

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <HistoryPage />
    </QueryClientProvider>,
  );
}

const list = () => screen.getByRole("list");
const links = () => within(list()).getAllByRole("link");

describe("HistoryPage behind FEATURE_HISTORY", () => {
  it.each([
    ["history_enabled: false", { history_enabled: false }],
    ["no history_enabled field (older config)", {}],
  ])("%s: the not-found view (notFound())", async (_, extra) => {
    configReply = () => config(extra);
    renderPage();
    await vi.waitFor(() => expect(notFound).toHaveBeenCalled());
  });

  it("dashed placeholders while /api/config loads; no rows fetched, no not-found", async () => {
    configReply = () => new Promise<Response>(() => {});
    const { container } = renderPage();
    const loading = container.querySelector("[data-slot='analyses-loading']")!;
    expect(loading.getAttribute("aria-busy")).toBe("true");
    expect(loading.querySelectorAll("[data-slot='placeholder']").length).toBeGreaterThan(0);
    await new Promise((r) => setTimeout(r, 20));
    expect(analysesCalls()).toBe(0);
    expect(notFound).not.toHaveBeenCalled();
  });

  it("a failed /api/config shows the shared load-failure line", async () => {
    configReply = () => envelope("internal_error", 500);
    renderPage();
    expect(await screen.findByText("Couldn't load this. Try again.")).toBeTruthy();
    expect(notFound).not.toHaveBeenCalled();
  });
});

describe("HistoryPage list", () => {
  it("keeps the API order with date · label, band (word + bars) and clip meta; each row opens /swing/[id]", async () => {
    const { container } = renderPage();
    await screen.findByText("9 Nov · Early extension");
    expect(screen.getByRole("heading", { level: 1, name: "Your analyses" })).toBeTruthy();
    expect(notFound).not.toHaveBeenCalled();

    const titles = Array.from(container.querySelectorAll("[data-slot='analysis-row'] .type-row-title")).map((el) => el.textContent);
    expect(titles).toEqual(["9 Nov · Early extension", "12 Nov · Loss of posture"]);
    expect(links().map((a) => a.getAttribute("href"))).toEqual(["/swing/a-1", "/swing/a-2"]);
    const bands = Array.from(container.querySelectorAll("[data-slot='confidence-band']"));
    expect(bands.map((b) => b.textContent)).toEqual(["confidence: high", "confidence: medium"]);
    expect(bands.map((b) => b.querySelectorAll("[data-lit='true']").length)).toEqual([3, 2]);
    const metas = Array.from(container.querySelectorAll("[data-slot='analysis-clip']")).map((el) => el.textContent);
    expect(metas).toEqual(["clip in swing library", "clip deleted"]);
  });

  it("rows are whole-row links ≥ 44px tall (min-h-14, full width), with a chevron and no delete control", async () => {
    renderPage();
    await screen.findByText("9 Nov · Early extension");
    for (const link of links()) {
      expect(link.className).toContain("min-h-14");
      expect(link.className).toContain("flex-1");
      expect(link.querySelector("svg.lucide-chevron-right")).toBeTruthy();
      expect(link.querySelectorAll("a, button")).toHaveLength(0);
    }
    expect(within(list()).queryAllByRole("button")).toHaveLength(0);
    expect(screen.queryByRole("checkbox")).toBeNull();
  });

  it("queued / rejection / failed rows: their finding, no band, still links", async () => {
    rows = [QUEUED, REJECTION, FAILED];
    const { container } = renderPage();
    await screen.findByText("9 Nov · Cannot analyse");
    const titles = Array.from(container.querySelectorAll(".type-row-title")).map((el) => el.textContent);
    expect(titles).toEqual(["9 Nov · Analysing…", "9 Nov · Cannot analyse", "9 Nov · Not analysed"]);
    expect(container.querySelector("[data-slot='confidence-band']")).toBeNull();
    expect(links().map((a) => a.getAttribute("href"))).toEqual(["/swing/a-3", "/swing/a-4", "/swing/a-5"]);
  });

  it("dashed placeholders while /api/analyses loads, never a spinner", async () => {
    analysesReply = () => new Promise<Response>(() => {});
    const { container } = renderPage();
    await vi.waitFor(() => expect(analysesCalls()).toBe(1));
    const loading = container.querySelector("[data-slot='analyses-loading']")!;
    expect(loading.getAttribute("aria-busy")).toBe("true");
    for (const box of Array.from(loading.querySelectorAll("[data-slot='placeholder']"))) {
      expect(box.querySelector("rect")?.getAttribute("stroke-dasharray")).toBe("5 4");
    }
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("a load failure shows 'Couldn't load this. Try again.' and Try again refetches", async () => {
    let calls = 0;
    analysesReply = () => (++calls === 1 ? envelope("internal_error", 500) : json({ rows }));
    const user = userEvent.setup();
    renderPage();
    expect(await screen.findByText("Couldn't load this. Try again.")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("9 Nov · Early extension")).toBeTruthy();
    expect(calls).toBe(2);
  });

  it("empty: 'No analyses yet.'", async () => {
    rows = [];
    renderPage();
    expect(await screen.findByText("No analyses yet.")).toBeTruthy();
    expect(screen.queryByRole("link")).toBeNull();
  });
});
