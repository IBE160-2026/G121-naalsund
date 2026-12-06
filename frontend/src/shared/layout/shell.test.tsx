// The signed-in app shell: rail content, top bar (≡ vs back), menu sheet, page header, slots.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { EvidencePanel, EvidenceProvider, useRegisterEvidence, type EvidenceModel } from "@/shared/evidence";

import { AppShell, PageHeader, RailContent, type ShellHeader, useRailNavigate, useShellHeader } from ".";

let pathname = "/swing/new";
vi.mock("next/navigation", () => ({
  usePathname: () => pathname,
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

let mockMode = true;

beforeEach(() => {
  pathname = "/swing/new";
  mockMode = true;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (url === "/api/config") {
        return new Response(JSON.stringify({ mock_mode: mockMode, consent: { version: "v", text: "t" } }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      }
      throw new Error(`unexpected ${url}`);
    }),
  );
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const classesOf = (el: Element) => el.getAttribute("class")?.split(/\s+/) ?? [];

function withQuery(node: ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return <QueryClientProvider client={client}>{node}</QueryClientProvider>;
}

function renderShell(page: ReactNode = <PageHeader title="New swing" />, slots: Partial<Record<"recentSwings" | "topBarRight" | "evidence", ReactNode>> = {}) {
  return render(
    withQuery(
      <AppShell recentSwings={slots.recentSwings ?? null} topBarRight={slots.topBarRight ?? null} evidence={slots.evidence ?? null}>
        {page}
      </AppShell>,
    ),
  );
}

const rail = (container: HTMLElement) => container.querySelector("[data-slot='rail']") as HTMLElement;

describe("RailContent", () => {
  it("shows the wordmark, New swing, the three links in order and no Swings heading", async () => {
    render(withQuery(<RailContent />));
    const nav = screen.getByRole("navigation", { name: "Main" });
    const links = within(nav).getAllByRole("link");
    expect(links.map((l) => [l.getAttribute("aria-label") ?? l.textContent, l.getAttribute("href")])).toEqual([
      ["AIcoach", "/swing/new"],
      ["New swing", "/swing/new"],
      ["Swing library", "/library"],
      ["Filming guide", "/guide"],
      ["Account", "/account"],
    ]);
    expect(links[0].querySelector("[data-size='rail']")).not.toBeNull();
    expect(classesOf(links[1])).toEqual(expect.arrayContaining(["bg-ink", "h-11", "w-full"]));
    expect(within(nav).queryByText("Swings")).toBeNull();
    expect(within(nav).queryByRole("heading")).toBeNull();
    for (const link of links.slice(2)) expect(classesOf(link)).toContain("min-h-11");
    expect(await within(nav).findByText("Mock mode")).toBeTruthy();
  });

  it.each([
    ["/swing/new", "New swing"],
    ["/account", "Account"],
    ["/library", "Swing library"],
  ])("marks the current page on %s", (path, label) => {
    pathname = path;
    render(withQuery(<RailContent />));
    const current = screen.getAllByRole("link").filter((l) => l.getAttribute("aria-current") === "page");
    expect(current.map((l) => l.textContent)).toEqual([label]);
  });

  it("shows a plain Mock mode footer only when mock_mode is true", async () => {
    render(withQuery(<RailContent />));
    const footer = await screen.findByText("Mock mode");
    expect(footer.tagName).toBe("P");
    expect(classesOf(footer)).toEqual(expect.arrayContaining(["type-meta", "text-ink-2"]));
    expect(footer.closest("a, button")).toBeNull();
  });

  it("has no Mock mode footer when mock_mode is false", async () => {
    mockMode = false;
    render(withQuery(<RailContent />));
    await waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled());
    await new Promise((r) => setTimeout(r, 20));
    expect(screen.queryByText("Mock mode")).toBeNull();
  });

  it("renders the recent-swings slot between New swing and the links", () => {
    render(withQuery(<RailContent recentSwings={<p>Recent</p>} />));
    const nav = screen.getByRole("navigation", { name: "Main" });
    const order = Array.from(nav.querySelectorAll("a, p")).map((el) => el.textContent);
    expect(order.indexOf("Recent")).toBe(order.indexOf("New swing") + 1);
  });
});

describe("AppShell", () => {
  it("puts the rail and top bar before the one <main>, which holds the page", () => {
    const { container } = renderShell(<p>Page body</p>);
    const mains = container.querySelectorAll("main");
    expect(mains).toHaveLength(1);
    expect(mains[0].textContent).toBe("Page body");
    const order = Array.from(container.querySelectorAll("[data-slot='rail'], [data-slot='top-bar'], main"));
    expect(order.map((el) => el.getAttribute("data-slot") ?? el.tagName)).toEqual(["rail", "top-bar", "MAIN"]);
  });

  it("lays out the rail, the thread and the breakpoints with the tokens", () => {
    const { container } = renderShell();
    expect(classesOf(rail(container))).toEqual(
      expect.arrayContaining(["hidden", "lg:block", "w-rail-width", "bg-paper-2", "border-r", "border-hairline", "sticky", "h-dvh"]),
    );
    const topBar = container.querySelector("[data-slot='top-bar']")!;
    expect(classesOf(topBar)).toContain("lg:hidden");
    const main = container.querySelector("main")!;
    expect(classesOf(main)).toEqual(expect.arrayContaining(["px-gutter-mobile", "md:px-8", "flex-1"]));
    const thread = container.querySelector("[data-slot='thread']")!;
    expect(classesOf(thread)).toEqual(expect.arrayContaining(["max-w-thread-width", "mx-auto", "lg:mx-0", "flex-1"]));
  });

  it("renders no third column while the evidence slot is empty", () => {
    const { container } = renderShell();
    expect(container.querySelector("[data-slot='evidence']")).toBeNull();
    expect(container.querySelector("aside")).toBeNull();
  });

  it("renders the evidence slot as is, after the thread column (the slot owns its aside)", () => {
    const { container } = renderShell(undefined, {
      evidence: (
        <aside data-slot="evidence" className="hidden min-[1344px]:block">
          Evidence
        </aside>
      ),
    });
    const aside = container.querySelector("aside[data-slot='evidence']")!;
    expect(aside.textContent).toBe("Evidence");
    expect(aside.parentElement!.getAttribute("data-slot")).toBe("app-shell");
    expect(aside.previousElementSibling!.getAttribute("data-slot")).toBe("shell-column");
    expect(container.querySelectorAll("aside")).toHaveLength(1);
  });

  it("with the Evidence panel in the slot: no third column until a page registers a model", () => {
    const model: EvidenceModel = {
      subtitle: "0 pins · Nothing measured yet.",
      entries: [{ kind: "placeholder", key: "address", layout: "frame", name: "Address frame" }],
    };
    function Page({ register }: { register: boolean }) {
      useRegisterEvidence(register ? model : null);
      return <PageHeader title="Account" />;
    }
    const shell = (register: boolean) =>
      withQuery(
        <EvidenceProvider>
          <AppShell recentSwings={null} topBarRight={null} evidence={<EvidencePanel />}>
            <Page register={register} />
          </AppShell>
        </EvidenceProvider>,
      );
    const { container, rerender } = render(shell(false));
    expect(container.querySelector("aside")).toBeNull();
    rerender(shell(true));
    const aside = container.querySelector("aside[data-slot='evidence']")!;
    expect(classesOf(aside)).toEqual(expect.arrayContaining(["hidden", "min-[1344px]:block", "w-evidence-width", "sticky"]));
    rerender(shell(false));
    expect(container.querySelector("aside")).toBeNull();
  });

  it("shows the top bar ≡ with aria-expanded, and the page title and meta as text", async () => {
    const { container } = renderShell(<PageHeader title="Account" meta="rory@example.com" />);
    const menu = screen.getByRole("button", { name: "Menu" });
    expect(menu.getAttribute("aria-expanded")).toBe("false");
    expect(classesOf(menu)).toContain("size-11");
    expect(screen.queryByRole("link", { name: "Back" })).toBeNull();
    const title = container.querySelector("[data-slot='top-bar-title']")!;
    expect(title.textContent).toBe("Accountrory@example.com");
    expect(title.querySelector("h1, h2, h3")).toBeNull();
    expect(classesOf(title.firstElementChild!)).toContain("type-page-title-mobile");
    expect(screen.getAllByRole("heading", { level: 1 }).map((h) => h.textContent)).toEqual(["Account"]);
  });

  it("shows a back chevron instead of ≡ when the page declares a back target", () => {
    renderShell(<PageHeader title="Result" backHref="/library" />);
    const back = screen.getByRole("link", { name: "Back" });
    expect(back.getAttribute("href")).toBe("/library");
    expect(classesOf(back)).toContain("size-11");
    expect(screen.queryByRole("button", { name: "Menu" })).toBeNull();
  });

  it("clears the top-bar title when the page header unmounts", () => {
    const { container, rerender } = renderShell(<PageHeader title="Account" />);
    expect(container.querySelector("[data-slot='top-bar-title']")).not.toBeNull();
    rerender(withQuery(<AppShell recentSwings={null} topBarRight={null} evidence={null}><p>none</p></AppShell>));
    expect(container.querySelector("[data-slot='top-bar-title']")).toBeNull();
  });

  it("keeps a newer page header's title when an older one unmounts", () => {
    const shell = (first: boolean) =>
      withQuery(
        <AppShell recentSwings={null} topBarRight={null} evidence={null}>
          {first ? <PageHeader title="Old" /> : null}
          <PageHeader title="New" />
        </AppShell>,
      );
    const { container, rerender } = render(shell(true));
    expect(container.querySelector("[data-slot='top-bar-title']")!.textContent).toBe("New");
    rerender(shell(false));
    expect(container.querySelector("[data-slot='top-bar-title']")!.textContent).toBe("New");
  });

  it("closes the menu sheet when the path changes without a menu link (browser back)", async () => {
    const user = userEvent.setup();
    const tree = () => withQuery(<AppShell recentSwings={null} topBarRight={null} evidence={null}><p>page</p></AppShell>);
    const { rerender } = render(tree());
    await user.click(screen.getByRole("button", { name: "Menu" }));
    await screen.findByRole("dialog", { name: "Menu" });
    pathname = "/account";
    rerender(tree());
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.getByRole("button", { name: "Menu" }).getAttribute("aria-expanded")).toBe("false");
  });

  it("closes the menu sheet when the window widens to 1024px or more", async () => {
    const listeners = new Set<() => void>();
    const query = {
      matches: false,
      addEventListener: (_: string, fn: () => void) => listeners.add(fn),
      removeEventListener: (_: string, fn: () => void) => listeners.delete(fn),
    };
    const matchMedia = vi.fn((q: string) => {
      expect(q).toBe("(min-width: 1024px)");
      return query;
    });
    vi.stubGlobal("matchMedia", matchMedia);
    try {
      const user = userEvent.setup();
      renderShell();
      await user.click(screen.getByRole("button", { name: "Menu" }));
      await screen.findByRole("dialog", { name: "Menu" });
      expect(listeners.size).toBe(1);
      query.matches = true;
      act(() => listeners.forEach((fn) => fn()));
      await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
      expect(listeners.size).toBe(0);
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("fills the top-bar right slot", () => {
    const { container } = renderShell(undefined, { topBarRight: <span>Chip</span> });
    expect(container.querySelector("[data-slot='top-bar-right']")!.textContent).toBe("Chip");
  });

  it("opens the menu sheet with the rail content and closes it on Esc, focus back on ≡", async () => {
    const user = userEvent.setup();
    renderShell();
    const menu = screen.getByRole("button", { name: "Menu" });
    await user.click(menu);
    const sheet = await screen.findByRole("dialog", { name: "Menu" });
    expect(menu.getAttribute("aria-expanded")).toBe("true");
    const nav = within(sheet).getByRole("navigation", { name: "Main" });
    expect(within(nav).getAllByRole("link").map((l) => l.getAttribute("href"))).toEqual([
      "/swing/new", "/swing/new", "/library", "/guide", "/account",
    ]);  // prettier-ignore
    expect(await within(nav).findByText("Mock mode")).toBeTruthy();
    expect(classesOf(within(sheet).getByText("Menu"))).toContain("sr-only");
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(menu.getAttribute("aria-expanded")).toBe("false");
    await waitFor(() => expect(document.activeElement).toBe(menu));
  });

  it("closes the menu sheet when one of its links is followed", async () => {
    const user = userEvent.setup();
    renderShell();
    await user.click(screen.getByRole("button", { name: "Menu" }));
    const sheet = await screen.findByRole("dialog", { name: "Menu" });
    const account = within(sheet).getByRole("link", { name: "Account" });
    account.addEventListener("click", (e) => e.preventDefault());
    await user.click(account);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("closes the menu sheet on a scrim tap", async () => {
    const user = userEvent.setup();
    renderShell();
    await user.click(screen.getByRole("button", { name: "Menu" }));
    await screen.findByRole("dialog", { name: "Menu" });
    await user.click(document.querySelector("[data-slot='sheet-scrim']")!);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });
});

describe("Story 5.3: the wordmark target and the slot's navigate callback", () => {
  it("homeHref reaches the rail and the top-bar wordmark; without it both open New swing", () => {
    const { container, rerender } = render(
      withQuery(<AppShell recentSwings={null} topBarRight={null} evidence={null} homeHref="/swing/a-9"><p>page</p></AppShell>),
    );
    const wordmarks = () => Array.from(container.querySelectorAll("a[aria-label='AIcoach']")).map((a) => a.getAttribute("href"));
    expect(container.querySelector("[data-slot='rail'] a[aria-label='AIcoach']")!.getAttribute("href")).toBe("/swing/a-9");
    expect(container.querySelector("[data-slot='top-bar'] a[aria-label='AIcoach']")!.getAttribute("href")).toBe("/swing/a-9");
    expect(screen.getAllByRole("link", { name: "New swing" })[0].getAttribute("href")).toBe("/swing/new");
    rerender(withQuery(<AppShell recentSwings={null} topBarRight={null} evidence={null}><p>page</p></AppShell>));
    expect(wordmarks()).toEqual(["/swing/new", "/swing/new"]);
  });

  it("slot content gets useRailNavigate, which closes the menu sheet even when the path stays", async () => {
    function SlotLink() {
      const onNavigate = useRailNavigate();
      return (
        <a href="#slot" onClick={(e) => { e.preventDefault(); onNavigate?.(); }}>
          Slot link
        </a>
      );
    }
    const user = userEvent.setup();
    renderShell(undefined, { recentSwings: <SlotLink /> });
    await user.click(screen.getByRole("button", { name: "Menu" }));
    const sheet = await screen.findByRole("dialog", { name: "Menu" });
    await user.click(within(sheet).getByRole("link", { name: "Slot link" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("outside the sheet the rail gives the slot no navigate callback", () => {
    let seen: unknown = "unset";
    function Probe() {
      seen = useRailNavigate();
      return null;
    }
    render(withQuery(<RailContent recentSwings={<Probe />} />));
    expect(seen).toBeUndefined();
  });
});

describe("PageHeader", () => {
  it("renders the h1, the meta line and one action above a hairline", () => {
    const { container } = render(<PageHeader title="Account" meta="Since today" action={<button type="button">Act</button>} />);
    const header = container.querySelector("[data-slot='page-header']")!;
    expect(classesOf(header)).toEqual(expect.arrayContaining(["border-b", "border-hairline"]));
    const h1 = screen.getByRole("heading", { level: 1, name: "Account" });
    expect(classesOf(h1)).toContain("type-page-title");
    expect(classesOf(screen.getByText("Since today"))).toEqual(expect.arrayContaining(["type-meta", "text-ink-2"]));
    expect(header.querySelector("[data-slot='page-header-action']")!.textContent).toBe("Act");
  });

  it("has no meta line or action slot when none is given", () => {
    const { container } = render(<PageHeader title="New swing" />);
    expect(container.querySelectorAll("p")).toHaveLength(0);
    expect(container.querySelector("[data-slot='page-header-action']")).toBeNull();
  });
});

describe("Story 4.11: the phone top bar carries the library status; the compact page header", () => {
  it("shows the library link under the title and meta in the top bar; title and meta wrap", () => {
    const { container } = renderShell(
      <PageHeader title="Fri 4 Dec 2026" meta="Analysed in 41 s · 120 fps · down the line" library={{ clipId: "c1" }} phoneCompact />,
    );
    const title = container.querySelector<HTMLElement>("[data-slot='top-bar-title']")!;
    expect(classesOf(title)).toContain("md:hidden");
    const [name, meta, library] = Array.from(title.children);
    expect(name.textContent).toBe("Fri 4 Dec 2026");
    expect(meta.textContent).toBe("Analysed in 41 s · 120 fps · down the line");
    for (const line of [name, meta]) {
      expect(classesOf(line)).toContain("break-words");
      expect(classesOf(line)).not.toContain("truncate");
    }
    expect(library.getAttribute("data-slot")).toBe("library-status");
    expect(library.tagName).toBe("A");
    expect(library.getAttribute("href")).toBe("/library/c1");
    expect(library.textContent).toBe("In your swing library ›");
    expect(classesOf(library)).toContain("min-h-11");
  });

  it("shows 'Clip deleted' for a deleted clip, and no status without a library", () => {
    const { container, rerender } = renderShell(<PageHeader title="Result" library={{ clipId: null }} />);
    const status = container.querySelector("[data-slot='top-bar-title'] [data-slot='library-status']")!;
    expect(status.textContent).toBe("Clip deleted");
    expect(status.tagName).toBe("P");
    rerender(withQuery(<AppShell recentSwings={null} topBarRight={null} evidence={null}><PageHeader title="Result" /></AppShell>));
    expect(container.querySelector("[data-slot='top-bar-title']")!.textContent).toBe("Result");
    expect(container.querySelector("[data-slot='library-status']")).toBeNull();
  });

  it("follows a library change and does not re-register for a new object with the same clip", () => {
    const seen = new Set<ShellHeader>();
    function Probe() {
      const header = useShellHeader();
      if (header) seen.add(header);
      return null;
    }
    // A new `{ clipId }` object on every render, as a page passes it.
    const tree = (clipId: string | null) =>
      withQuery(
        <AppShell recentSwings={null} topBarRight={null} evidence={null}>
          <PageHeader title="Result" library={{ clipId }} />
          <Probe />
        </AppShell>,
      );
    const { container, rerender } = render(tree("c1"));
    expect(seen.size).toBe(1);
    rerender(tree("c1"));
    rerender(tree("c1"));
    // The same clip keeps the registered header (deps compare the clip ID, not the object).
    expect(seen.size).toBe(1);
    expect(container.querySelector("[data-slot='library-status']")!.getAttribute("href")).toBe("/library/c1");
    rerender(tree(null));
    expect(container.querySelector("[data-slot='library-status']")!.textContent).toBe("Clip deleted");
  });

  it("phoneCompact: below md only an sr-only h1; no meta, action or hairline there", () => {
    const { container } = render(
      <PageHeader
        title="Fri 4 Dec 2026"
        meta="Analysed in 41 s"
        action={<a href="/library/c1">In your swing library ›</a>}
        library={{ clipId: "c1" }}
        phoneCompact
      />,
    );
    const header = container.querySelector<HTMLElement>("[data-slot='page-header']")!;
    expect(header.getAttribute("data-compact")).toBe("phone");
    // `contents` below md: no box, so no hairline and no column gap above the next block.
    expect(classesOf(header)).toContain("max-md:contents");
    expect(classesOf(container.querySelector("[data-slot='page-header-text']")!)).toContain("max-md:contents");
    const h1 = screen.getByRole("heading", { level: 1, name: "Fri 4 Dec 2026" });
    expect(classesOf(h1)).toEqual(expect.arrayContaining(["max-md:sr-only", "type-page-title"]));
    expect(classesOf(screen.getByText("Analysed in 41 s"))).toContain("max-md:hidden");
    expect(classesOf(container.querySelector("[data-slot='page-header-action']")!)).toContain("max-md:hidden");
  });

  it("without phoneCompact the header is as before (opt-in)", () => {
    const { container } = render(<PageHeader title="Account" meta="Since today" action={<span>Act</span>} />);
    const header = container.querySelector<HTMLElement>("[data-slot='page-header']")!;
    expect(header.getAttribute("data-compact")).toBeNull();
    expect(container.innerHTML).not.toMatch(/max-md:/);
  });
});
