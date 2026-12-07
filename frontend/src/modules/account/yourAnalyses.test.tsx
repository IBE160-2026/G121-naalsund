import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  ANALYSES_POLL_MS,
  type AnalysisListOut,
  type AnalysisListRow,
  analysesPollInterval,
  queryKeys,
  setUnauthorizedHandler,
} from "@/shared/api";
import { analysisDate } from "@/shared/ui";

import { AccountPage } from ".";

const replace = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace, push: vi.fn() }),
  usePathname: () => "/account",
}));

const YEAR = new Date().getFullYear();
const THIS_YEAR = `${YEAR}-11-09T12:00:00Z`;
const OLD = "2024-03-02T12:00:00Z";
const SHEET = "Delete this analysis?";
const FAILED_LINE = "Couldn't delete. Nothing was removed. Try again.";
const HINT = "You can delete this once the analysis has finished.";

function row(overrides: Partial<AnalysisListRow>): AnalysisListRow {
  return {
    analysis_id: "a-1",
    clip_id: "c-1",
    created_at: THIS_YEAR,
    status: "result",
    main_finding_label: "Early extension",
    band: "high",
    ...overrides,
  };
}

const RESULT = row({});
const REJECTION = row({ analysis_id: "a-2", clip_id: "c-2", status: "rejection", main_finding_label: "Cannot analyse", band: null });
const FAILED = row({ analysis_id: "a-3", clip_id: "c-3", status: "failed", main_finding_label: null, band: null });
const QUEUED = row({ analysis_id: "a-4", clip_id: "c-4", status: "queued", main_finding_label: null, band: null });
const RUNNING = row({ analysis_id: "a-5", clip_id: "c-5", status: "running", main_finding_label: null, band: null });
const CLIP_DELETED = row({ analysis_id: "a-6", clip_id: null, created_at: OLD, main_finding_label: "Loss of posture", band: "medium" });
const NO_LABEL = row({ analysis_id: "a-7", clip_id: "c-7", main_finding_label: null, band: null });
const ALL = [RESULT, REJECTION, FAILED, QUEUED, RUNNING, CLIP_DELETED, NO_LABEL];

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}
const envelope = (code: string, status: number) => json({ error: { code, message: `server ${code}` } }, status);

type Reply = Response | Error | Promise<Response>;
let rows: AnalysisListRow[];
let historyEnabled: boolean | undefined;
let analysesCount: number | undefined;
let analysesReply: () => Reply;
let deleteReply: () => Reply;
let fetchMock: ReturnType<typeof vi.fn>;
const unauthorized = vi.fn();
const deleteCalls = () =>
  fetchMock.mock.calls.filter(([, init]) => (init as RequestInit | undefined)?.method === "DELETE");

beforeEach(() => {
  replace.mockReset();
  unauthorized.mockReset();
  setUnauthorizedHandler(unauthorized);
  rows = ALL;
  historyEnabled = false;
  analysesCount = undefined;
  analysesReply = () => json({ rows } satisfies AnalysisListOut);
  deleteReply = () => new Response(null, { status: 204 });
  fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    let reply: Reply;
    if (init?.method === "DELETE") reply = deleteReply();
    else if (url === "/api/me")
      reply = json({ email: "rory@example.com", analyses_count: analysesCount ?? rows.length, clips_count: 1 });
    else if (url === "/api/config")
      reply = json({ mock_mode: true, chat_enabled: true, ...(historyEnabled === undefined ? {} : { history_enabled: historyEnabled }) });
    else if (url === "/api/analyses") reply = analysesReply();
    else if (url === "/api/clips") reply = json({ rows: [], count: 0, limit: 50 });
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

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  const invalidate = vi.spyOn(client, "invalidateQueries");
  const view = render(
    <QueryClientProvider client={client}>
      <AccountPage />
    </QueryClientProvider>,
  );
  return { client, invalidate, ...view };
}

const section = () => screen.getByRole("region", { name: "Your analyses" });
const rowOf = (container: HTMLElement, analysisId: string) =>
  container.querySelectorAll<HTMLElement>("[data-slot='analysis-row']")[ALL.findIndex((r) => r.analysis_id === analysisId)];
const titles = (container: HTMLElement) =>
  Array.from(container.querySelectorAll("[data-slot='analysis-row'] .type-row-title")).map((el) => el.textContent);

async function loaded() {
  const view = renderPage();
  await screen.findByText(`9 Nov · Early extension`);
  return view;
}

describe("analysisDate", () => {
  it("is '9 Nov' this year and '2 Mar 2024' another year (en-GB, local time)", () => {
    expect(analysisDate(THIS_YEAR)).toBe("9 Nov");
    expect(analysisDate(OLD)).toBe("2 Mar 2024");
  });
});

describe("Your analyses", () => {
  it("sits under the email as an h2 section, above Sign out and Delete account", async () => {
    await loaded();
    const heading = screen.getByRole("heading", { level: 2, name: "Your analyses" });
    const email = screen.getByText("rory@example.com");
    expect(email.compareDocumentPosition(heading) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const signOut = screen.getByRole("button", { name: "Sign out" });
    expect(section().compareDocumentPosition(signOut) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByRole("button", { name: "Delete account" })).toBeTruthy();
    expect(screen.queryByText(/See all/i)).toBeNull();
  });

  it("maps each status to 'date · finding', the band and the clip meta; rows are not links and have no chevron", async () => {
    const { container } = await loaded();
    expect(titles(container)).toEqual([
      "9 Nov · Early extension",
      "9 Nov · Cannot analyse",
      "9 Nov · Not analysed",
      "9 Nov · Analysing…",
      "9 Nov · Analysing…",
      "2 Mar 2024 · Loss of posture",
      "9 Nov",
    ]);
    const metas = Array.from(container.querySelectorAll("[data-slot='analysis-clip']")).map((el) => el.textContent);
    expect(metas).toEqual([...Array(5).fill("clip in swing library"), "clip deleted", "clip in swing library"]);
    expect(within(section()).queryAllByRole("link")).toHaveLength(0);
    expect(section().querySelector("svg.lucide-chevron-right")).toBeNull();
    // The shared row draws the band (word + bars) for results with a band only (Story 7.1).
    const bands = (id: string) => rowOf(container, id).querySelector("[data-slot='confidence-band']");
    expect(bands("a-1")?.textContent).toBe("confidence: high");
    expect(bands("a-6")?.getAttribute("data-level")).toBe("medium");
    for (const id of ["a-2", "a-3", "a-4", "a-5", "a-7"]) expect(bands(id)).toBeNull();
  });

  it("each row ends in a 44×44 ink-2 trash button labelled 'Delete analysis'", async () => {
    const { container } = await loaded();
    const button = within(rowOf(container, "a-1")).getByRole("button", { name: "Delete analysis" });
    expect(button.className).toContain("size-11");
    expect(button.className).toContain("text-ink-2");
    expect(button.querySelector("svg.lucide-trash-2")).toBeTruthy();
    expect(button.hasAttribute("aria-disabled")).toBe(false);
    expect(within(section()).getAllByRole("button", { name: "Delete analysis" })).toHaveLength(ALL.length);
  });

  it.each(["a-4", "a-5"])("queued/running (%s): trash aria-disabled, focusable, described, opens no sheet", async (id) => {
    const user = userEvent.setup();
    const { container } = await loaded();
    const button = within(rowOf(container, id)).getByRole("button", { name: "Delete analysis" });
    expect(button.getAttribute("aria-disabled")).toBe("true");
    expect(button.hasAttribute("disabled")).toBe(false);
    expect(document.getElementById(button.getAttribute("aria-describedby") ?? "")?.textContent).toBe(HINT);
    button.focus();
    expect(document.activeElement).toBe(button);
    await user.click(button);
    await user.keyboard("{Enter}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(deleteCalls()).toHaveLength(0);
  });

  it("dashed placeholders while loading, never a spinner", async () => {
    analysesReply = () => new Promise<Response>(() => {});
    renderPage();
    await screen.findByText("rory@example.com");
    const loading = section().querySelector("[data-slot='analyses-loading']")!;
    expect(loading.getAttribute("aria-busy")).toBe("true");
    const boxes = loading.querySelectorAll("[data-slot='placeholder']");
    expect(boxes.length).toBeGreaterThan(0);
    for (const box of Array.from(boxes)) {
      expect(box.querySelector("rect")?.getAttribute("stroke-dasharray")).toBe("5 4");
    }
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("a load failure shows the shared line, and Try again refetches", async () => {
    let calls = 0;
    analysesReply = () => (++calls === 1 ? envelope("internal_error", 500) : json({ rows }));
    const user = userEvent.setup();
    renderPage();
    expect(await within(await screen.findByRole("region", { name: "Your analyses" })).findByText("Couldn't load this. Try again.")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("9 Nov · Early extension")).toBeTruthy();
  });

  it("empty: 'No analyses yet.' with Sign out and Delete account still there", async () => {
    rows = [];
    renderPage();
    expect(await screen.findByText("No analyses yet.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Delete account" })).toBeTruthy();
    expect(screen.queryByText(/See all/i)).toBeNull();
  });
});

describe("See all n analyses (Story 7.1)", () => {
  const seeAll = () => within(section()).queryByRole("link", { name: /^See all/ });

  it("flag on: 'See all n analyses' under the list, n from /api/me (not the row count), to /history", async () => {
    historyEnabled = true;
    analysesCount = 3;
    const { container } = await loaded();
    const link = await within(section()).findByRole("link", { name: "See all 3 analyses" });
    expect(link.getAttribute("href")).toBe("/history");
    expect(link.className).toContain("min-h-11");
    const list = container.querySelector("[data-slot='analyses-list']")!;
    expect(list.compareDocumentPosition(link) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("flag on with a count of 1: 'See all 1 analysis'", async () => {
    historyEnabled = true;
    analysesCount = 1;
    await loaded();
    expect(await within(section()).findByRole("link", { name: "See all 1 analysis" })).toBeTruthy();
  });

  it("flag on but the list failed to load: the load-failure line and no link", async () => {
    historyEnabled = true;
    analysesCount = 3;
    analysesReply = () => envelope("internal_error", 500);
    renderPage();
    expect(await screen.findByText("Couldn't load this. Try again.")).toBeTruthy();
    await new Promise((r) => setTimeout(r, 20));
    expect(seeAll()).toBeNull();
  });

  it("flag on with a count of 0: no link, 'No analyses yet.'", async () => {
    historyEnabled = true;
    rows = [];
    renderPage();
    expect(await screen.findByText("No analyses yet.")).toBeTruthy();
    await new Promise((r) => setTimeout(r, 20));
    expect(seeAll()).toBeNull();
  });

  it.each([
    ["history_enabled: false", false],
    ["no history_enabled field", undefined],
  ])("%s: no link", async (_, flag) => {
    historyEnabled = flag;
    analysesCount = 3;
    await loaded();
    await vi.waitFor(() => expect(fetchMock.mock.calls.some(([url]) => url === "/api/config")).toBe(true));
    await new Promise((r) => setTimeout(r, 20));
    expect(seeAll()).toBeNull();
  });
});

describe("Delete an analysis from the account page", () => {
  async function openSheet(id = "a-1") {
    const user = userEvent.setup();
    const view = await loaded();
    const opener = within(rowOf(view.container, id)).getByRole("button", { name: "Delete analysis" });
    await user.click(opener);
    const dialog = await screen.findByRole("dialog", { name: SHEET });
    return { user, opener, dialog, ...view };
  }
  const confirm = (dialog: HTMLElement) => within(dialog).getByRole("button", { name: "Delete analysis" });

  it("opens the sheet with the approved copy and focus on the title; Cancel closes back to the trash", async () => {
    const { user, opener, dialog } = await openSheet();
    expect(within(dialog).getByText("Its result and key frames are removed. The swing clip stays in your swing library.")).toBeTruthy();
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole("heading", { name: SHEET })));
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(opener));
    expect(deleteCalls()).toHaveLength(0);
  });

  it("confirm: DELETE with the CSRF header, closes, invalidates analyses/clips/me/analysis and the row goes", async () => {
    const { user, dialog, container, invalidate } = await openSheet();
    rows = ALL.filter((r) => r.analysis_id !== "a-1");
    await user.click(confirm(dialog));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    const [url, init] = deleteCalls()[0] as [string, RequestInit];
    expect(url).toBe("/api/analyses/a-1");
    expect((init.headers as Record<string, string>)["X-Requested-With"]).toBe("aicoach");
    expect(init.credentials).toBe("same-origin");
    expect(titles(container)).not.toContain("9 Nov · Early extension");
    expect(titles(container)).toHaveLength(ALL.length - 1);
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.analyses });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.clips });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.me });
    expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.analysis("a-1") });
    // The trash went with the row: focus falls to the section heading, not <body>.
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole("heading", { level: 2, name: "Your analyses" })));
  });

  it("while in flight: actions disabled, Esc does not close", async () => {
    let finish: (r: Response) => void = () => {};
    deleteReply = () => new Promise<Response>((resolve) => (finish = resolve));
    const { user, dialog } = await openSheet();
    await user.click(confirm(dialog));
    await waitFor(() => expect(confirm(dialog).hasAttribute("disabled")).toBe(true));
    expect(within(dialog).getByRole("button", { name: "Cancel" }).hasAttribute("disabled")).toBe(true);
    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog", { name: SHEET })).toBeTruthy();
    finish(new Response(null, { status: 204 }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it.each([
    ["a 500", () => envelope("internal_error", 500)],
    ["a network error", () => new TypeError("Failed to fetch")],
    ["a 409", () => envelope("analysis_in_progress", 409)],
  ])("on %s keeps the sheet open with the failure line; a retry succeeds", async (_, reply) => {
    deleteReply = reply;
    const { user, dialog } = await openSheet();
    await user.click(confirm(dialog));
    const alert = await within(dialog).findByRole("alert");
    expect(alert.textContent).toContain(FAILED_LINE);
    expect(confirm(dialog).hasAttribute("disabled")).toBe(false);

    deleteReply = () => new Response(null, { status: 204 });
    rows = ALL.filter((r) => r.analysis_id !== "a-1");
    await user.click(confirm(dialog));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(deleteCalls()).toHaveLength(2);
    expect(unauthorized).not.toHaveBeenCalled();
  });

  it("reopening the sheet clears an old failure", async () => {
    deleteReply = () => envelope("internal_error", 500);
    const { user, opener, dialog } = await openSheet();
    await user.click(confirm(dialog));
    await within(dialog).findByRole("alert");
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await user.click(opener);
    await screen.findByRole("dialog", { name: SHEET });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("a signed-out 401 runs the app's sign-in redirect, with no failure line", async () => {
    deleteReply = () => envelope("session_invalid", 401);
    const { user, dialog } = await openSheet();
    await user.click(confirm(dialog));
    await waitFor(() => expect(unauthorized).toHaveBeenCalled());
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("useAnalyses polling", () => {
  it("polls about every 2 s only while an analysis is queued or running", () => {
    expect(analysesPollInterval(undefined)).toBe(false);
    expect(analysesPollInterval({ rows: [RESULT, FAILED, CLIP_DELETED] })).toBe(false);
    expect(analysesPollInterval({ rows: [RESULT, QUEUED] })).toBe(ANALYSES_POLL_MS);
    expect(analysesPollInterval({ rows: [RUNNING] })).toBe(2000);
  });
});
