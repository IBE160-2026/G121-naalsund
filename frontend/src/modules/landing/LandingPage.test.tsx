import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { queryKeys } from "@/shared/api";

import { LandingPage } from ".";

function stubConfig(mockMode: boolean) {
  const fetchMock = vi.fn(async () =>
    new Response(JSON.stringify({ mock_mode: mockMode }), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    }),
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderLanding(mockMode = false) {
  const fetchMock = stubConfig(mockMode);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const view = render(
    <QueryClientProvider client={client}>
      <LandingPage />
    </QueryClientProvider>,
  );
  return { ...view, client, fetchMock };
}

const classesOf = (el: Element) => (el.getAttribute("class") ?? "").split(/\s+/);
const exampleCard = () => screen.getByRole("region", { name: "Example result" });

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("Landing page structure", () => {
  it("has the shared header before exactly one main, and no placeholder wordmark h1", () => {
    const { container } = renderLanding();
    const header = screen.getByRole("banner");
    const mains = container.querySelectorAll("main");
    expect(mains).toHaveLength(1);
    expect(header.compareDocumentPosition(mains[0]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const nav = within(header).getByRole("navigation", { name: "Main" });
    expect(within(nav).getAllByRole("link").map((a) => a.textContent)).toEqual([
      "How it works",
      "When it says no",
      "Sign in",
      "Create account",
    ]);
    const h1s = screen.getAllByRole("heading", { level: 1 });
    expect(h1s.map((h) => h.textContent)).toEqual(["Send one swing. Hear what a coach would tell you."]);
  });

  it("orders the five sections with their h2s, on alternating bands", () => {
    renderLanding();
    const h2s = screen.getAllByRole("heading", { level: 2 });
    expect(h2s.map((h) => h.textContent)).toEqual([
      "The coach talks. The evidence stays pinned.",
      "One swing fits inside a range session.",
      "Three faults, checked against a fixed rule table.",
      "When it can’t tell, it says so.",
      "Your coach is waiting for one swing.",
    ]);
    const bands = h2s.map((h) => classesOf(h.closest("section")!));
    expect(bands.map((c) => c.find((x) => /^bg-/.test(x)))).toEqual([
      "bg-card",
      "bg-paper",
      "bg-card",
      "bg-paper",
      "bg-ink",
    ]);
    for (const h of h2s) {
      expect(classesOf(h)).toEqual(expect.arrayContaining(["type-screen-headline-mobile", "md:type-display-section"]));
    }
  });

  it("puts the anchor ids on the film → send → read row and the honesty cards", () => {
    const { container } = renderLanding();
    const how = container.querySelector("#how-it-works")!;
    expect(how.tagName).toBe("SECTION");
    expect(within(how as HTMLElement).getByRole("heading", { level: 2 }).textContent).toBe(
      "One swing fits inside a range session.",
    );
    const no = container.querySelector("#when-it-says-no")!;
    expect(within(no as HTMLElement).getByRole("heading", { level: 2 }).textContent).toBe(
      "When it can’t tell, it says so.",
    );
  });
});

describe("Hero", () => {
  it("has the headline, body, both CTAs and the meta line", () => {
    renderLanding();
    const h1 = screen.getByRole("heading", { level: 1 });
    expect(classesOf(h1)).toContain("lg:type-display-hero");
    const body = screen.getByText(
      "Film one swing down the line. The coach names the fault, says how sure it is, and gives you one drill. Then you can ask it why.",
    );
    expect(classesOf(body)).toEqual(expect.arrayContaining(["type-body-lg", "text-ink-2"]));
    const hero = h1.closest("[data-slot='hero']") as HTMLElement;
    const create = within(hero).getByRole("link", { name: "Create account" });
    expect(create.getAttribute("href")).toBe("/signup");
    expect(classesOf(create)).toEqual(expect.arrayContaining(["bg-clay", "min-h-14", "md:min-h-13", "whitespace-normal", "w-full"]));
    const guide = within(hero).getByRole("link", { name: "Read the filming guide" });
    expect(guide.getAttribute("href")).toBe("/guide");
    expect(classesOf(guide)).toEqual(expect.arrayContaining(["border-ink", "min-h-14", "md:min-h-13", "whitespace-normal", "w-full"]));
    for (const cta of [create, guide]) expect(classesOf(cta)).not.toContain("whitespace-nowrap");
    const meta = screen.getByText("For golfers between +2 and 15 handicap. A practice tool, not for competitive rounds.");
    expect(classesOf(meta)).toEqual(expect.arrayContaining(["type-meta", "text-ink-2"]));
    expect(classesOf(hero)).toEqual(expect.arrayContaining(["px-gutter-mobile", "lg:px-[80px]"]));
  });
});

describe("Example result card", () => {
  it("is labelled Example result, 720px wide at most, and the only element with shadow-hero", () => {
    const { container } = renderLanding();
    const card = exampleCard();
    expect(card.tagName).toBe("SECTION");
    expect(classesOf(card)).toEqual(expect.arrayContaining(["max-w-[720px]", "w-full", "bg-card", "shadow-hero"]));
    expect(screen.getByText("Example result")).toBeTruthy();
    const shadowed = Array.from(container.querySelectorAll("*")).filter((el) => classesOf(el).includes("shadow-hero"));
    expect(shadowed).toEqual([card]);
  });

  it("holds the mockup's copy: coach line, pinned measurement, feel cue, composer, Evidence column", () => {
    renderLanding();
    const card = within(exampleCard());
    expect(card.getByText("Tue 11 Nov 2026")).toBeTruthy();
    expect(classesOf(card.getByText("Coach"))).toEqual(expect.arrayContaining(["type-coach-name", "text-clay"]));
    expect(card.getByText("18:04")).toBeTruthy();
    expect(card.getByText("Your hips are moving toward the ball through impact. That’s early extension, and I’m sure of it.")).toBeTruthy();
    const measure = card.getByText("7% of body height");
    expect(classesOf(measure)).toEqual(expect.arrayContaining(["measure-in-serif", "text-evidence-teal"]));
    expect(classesOf(card.getByText("[3]"))).toContain("text-evidence-teal");
    expect(measure.parentElement!.textContent).toBe("Hips moved 7% of body height[3] from address to impact. Rule: 4%.");
    expect(card.getByText("It may feel like you stay down, but at impact your hips have moved toward the ball.")).toBeTruthy();
    expect(classesOf(card.getByText("“"))).toContain("text-clay");
    expect(card.getByText("Ask about this result…")).toBeTruthy();
    expect(card.getByText("Answers are based only on this analysis.")).toBeTruthy();
    expect(card.getByText("Evidence")).toBeTruthy();
    expect(card.getByText("3 pins")).toBeTruthy();
    expect(card.getByText("Address")).toBeTruthy();
    expect(card.getByText("Impact")).toBeTruthy();
    expect(card.getByRole("img", { name: "Impact key frame: hips moved toward the ball" })).toBeTruthy();
    expect(card.getByText("Hip movement toward the ball")).toBeTruthy();
    expect(classesOf(card.getByText("7%"))).toContain("text-evidence-teal");
    expect(card.getByText("of body height")).toBeTruthy();
    expect(card.getByText("address → impact")).toBeTruthy();
    const band = card.getByText("confidence: high");
    expect(classesOf(band)).toContain("text-confidence-high");
    expect(band.querySelectorAll("[data-lit='true']")).toHaveLength(3);
  });

  it("has nothing focusable or announced as a control inside it", () => {
    renderLanding();
    const card = exampleCard();
    expect(card.querySelectorAll("a, button, input, textarea, select, [tabindex], [contenteditable]")).toHaveLength(0);
    expect(within(card).queryAllByRole("button")).toHaveLength(0);
    expect(within(card).queryAllByRole("textbox")).toHaveLength(0);
    expect(within(card).queryAllByRole("link")).toHaveLength(0);
    expect(card.querySelector("[data-slot='pretend-composer']")!.getAttribute("aria-hidden")).toBe("true");
    for (const svg of Array.from(card.querySelectorAll("svg"))) {
      expect(svg.getAttribute("focusable")).toBe("false");
    }
  });
});

describe("Sections below the hero", () => {
  it("shows the legend rows and the pinned measurement with its ruler", () => {
    const { container } = renderLanding();
    const legend = within(container.querySelector("[data-slot='legend']") as HTMLElement);
    expect(classesOf(legend.getByText("Coach says"))).toEqual(expect.arrayContaining(["text-clay", "type-coach-name"]));
    expect(legend.getByText("Plain language, with a feel cue.")).toBeTruthy();
    expect(classesOf(legend.getByText("7% of body height"))).toContain("text-evidence-teal");
    expect(legend.getByText("Measured from your clip, pinned.")).toBeTruthy();
    expect(legend.getByText("Dashed means inferred, not measured.")).toBeTruthy();
    const dashed = container.querySelector("[data-slot='dashed-sample'] line")!;
    expect(dashed.getAttribute("stroke-dasharray")).toBe("5 4");
    expect(legend.getByRole("figure", { name: "Example: the coach’s words with a pinned measurement" })).toBeTruthy();
    expect(legend.getByText("coach says")).toBeTruthy();
    expect(legend.getByText("measured, pinned")).toBeTruthy();
    expect(legend.getByText("Your hips moved", { exact: false }).textContent).toBe("Your hips moved 7%[3] toward the ball.");
    expect(legend.getByRole("img", { name: "7% against a rule of 4%, on a scale from 0% to 10%" })).toBeTruthy();
    for (const tick of ["0%", "rule 4%", "10%"]) expect(legend.getByText(tick)).toBeTruthy();
  });

  it("shows the three steps with meta, title, text and an illustration each", () => {
    const { container } = renderLanding();
    const how = within(container.querySelector("#how-it-works") as HTMLElement);
    const steps = how.getAllByRole("heading", { level: 3 }).map((h) => h.textContent);
    expect(steps).toEqual(["Film down the line", "Send the clip", "Read the answer"]);
    for (const meta of ["18:02 · film", "18:03 · send", "18:04 · read"]) {
      expect(classesOf(how.getByText(meta))).toContain("type-mono-meta");
    }
    expect(how.getByText("Phone at hand height, 2.4–3.7 m behind you.")).toBeTruthy();
    expect(how.getByText("One swing, max 15 s. It goes into your swing library.")).toBeTruthy();
    expect(how.getByText("One fault, how sure it is, one drill, one mobility exercise.")).toBeTruthy();
    const camera = how.getByRole("img", { name: /phone stands 2\.4–3\.7 m behind the player/ });
    expect(camera.textContent).toContain("2.4–3.7 m");
    expect(camera.textContent).toContain("target");
    expect(how.getByText("7-iron_dtl.mov")).toBeTruthy();
    expect(how.getByText("3.8 s")).toBeTruthy();
    expect(how.getByText("Early extension")).toBeTruthy();
    expect(how.getByText("confidence: high")).toBeTruthy();
    expect(classesOf(how.getByText("Wall drill · 90/90 hip rotation"))).toContain("text-clay");
  });

  it("shows the three fault tiles with a labelled key frame, mono teal measurement and clay drill", () => {
    const { container } = renderLanding();
    const tiles = Array.from(container.querySelectorAll("[data-slot='fault-tile']")) as HTMLElement[];
    expect(tiles).toHaveLength(3);
    const expected = [
      ["Early extension", "hips toward the ball,address → impact", "Drill: Wall drill", "impact"],
      ["Loss of posture", "posture angle change,downswing vs address", "Drill: Alignment-stick drill", "posture"],
      ["Over the top", "hand path in transition,above the backswing", "Drill: Pump drill", "over-the-top"],
    ];
    tiles.forEach((tile, i) => {
      const [name, measure, drill, frame] = expected[i];
      const t = within(tile);
      expect(classesOf(t.getByRole("heading", { level: 3 }))).toContain("type-card-title-lg");
      expect(t.getByRole("heading", { level: 3 }).textContent).toBe(name);
      const m = tile.querySelector(".type-mono-meta")!;
      expect(m.textContent).toBe(measure);
      expect(classesOf(m)).toContain("text-evidence-teal");
      expect(classesOf(t.getByText(drill))).toContain("text-clay");
      const svg = t.getByRole("img");
      expect(svg.getAttribute("aria-label")).toBeTruthy();
      expect(svg.getAttribute("data-variant")).toBe(frame);
    });
    expect(within(tiles[2]).getByText("Capped at medium confidence")).toBeTruthy();
  });

  it("shows the honesty cards: cannot analyse, no verified fault (dashed unverified card), grounded refusal", () => {
    const { container } = renderLanding();
    const section = container.querySelector("#when-it-says-no") as HTMLElement;
    const s = within(section);
    expect(s.getByText("Three answers the coach gives instead of guessing.")).toBeTruthy();
    expect(s.getByRole("heading", { level: 3, name: "Cannot analyse" })).toBeTruthy();
    expect(s.getByText("I won’t guess from this clip. Here’s why:")).toBeTruthy();
    for (const text of [
      "Face-on view detected",
      "Step 1 · Down the line only",
      "Feet out of frame",
      "Step 5 · Whole body + club",
      "Filmed at 24 fps",
      "Step 4 · 120 fps recommended",
    ]) {
      expect(s.getByText(text)).toBeTruthy();
    }
    expect(s.getByRole("heading", { level: 3, name: "No verified fault found" })).toBeTruthy();
    expect(s.getByText("None of my three rules fired on Nelly’s swing, so I won’t prescribe a drill.")).toBeTruthy();
    const unverified = section.querySelector("[data-slot='unverified-card']") as HTMLElement;
    expect(unverified.querySelector("rect")!.getAttribute("stroke-dasharray")).toBe("5 4");
    expect(within(unverified).getByText("Unverified — confirm with a coach")).toBeTruthy();
    expect(within(unverified).getByText("Your hips appear to move away from the target in the backswing.")).toBeTruthy();
    const low = within(unverified).getByText("confidence: low");
    expect(classesOf(low)).toContain("text-confidence-low");
    expect(low.querySelectorAll("[data-lit='true']")).toHaveLength(1);
    expect(low.querySelectorAll("[data-lit='false']")).toHaveLength(2);
    const refusal = within(section.querySelector("[data-slot='grounded-refusal']") as HTMLElement);
    expect(classesOf(refusal.getByText("Should I change my grip as well?"))).toEqual(
      expect.arrayContaining(["bg-ink", "text-ink-on-dark"]),
    );
    expect(
      refusal.getByText(
        "I didn’t measure your grip in this clip, so I can’t tell you. Stick with the wall drill for now, and ask a coach about grip.",
      ),
    ).toBeTruthy();
    expect(refusal.getByText("Answers are based only on this analysis.")).toBeTruthy();
  });

  it("closes on the ink band with the CTA, the privacy line and the footer line", () => {
    const { container } = renderLanding();
    const band = container.querySelector("[data-slot='closing']") as HTMLElement;
    const b = within(band);
    expect(classesOf(b.getByRole("heading", { level: 2 }))).toContain("text-ink-on-dark");
    expect(classesOf(b.getByText("Create an account, film a down-the-line clip, and read the answer at the range."))).toContain(
      "text-ink-on-dark-2",
    );
    const cta = b.getByRole("link", { name: "Create account" });
    expect(cta.getAttribute("href")).toBe("/signup");
    expect(classesOf(cta)).toContain("bg-clay");
    expect(
      classesOf(b.getByText("Your clips are private. Each one stays in your swing library until you delete it.")),
    ).toContain("text-ink-on-dark-2");
    expect(
      b.getByText(
        "AIcoach is a practice tool — not for use during a competitive round. Mobility exercises are generic guidance, not medical advice.",
      ),
    ).toBeTruthy();
  });
});

describe("Illustrations", () => {
  it("labels every informative SVG and hides the decorative ones", () => {
    const { container } = renderLanding();
    const svgs = Array.from(container.querySelectorAll("svg"));
    expect(svgs.length).toBeGreaterThan(10);
    for (const svg of svgs) {
      expect(svg.getAttribute("focusable")).toBe("false");
      const labelled = svg.getAttribute("role") === "img" && !!svg.getAttribute("aria-label");
      const hidden = svg.getAttribute("aria-hidden") === "true";
      expect(labelled !== hidden).toBe(true);
    }
    // The five key frames with meaning are labelled; the clip thumbnail is decorative.
    const frames = Array.from(container.querySelectorAll("[data-slot='key-frame']"));
    expect(frames.filter((f) => f.getAttribute("role") === "img")).toHaveLength(5);
    expect(frames.filter((f) => f.getAttribute("aria-hidden") === "true")).toHaveLength(1);
  });

  it("paints the SVGs only with token classes (no fill or stroke attributes)", () => {
    const { container } = renderLanding();
    for (const el of Array.from(container.querySelectorAll("svg, svg *"))) {
      expect(el.getAttribute("fill")).toBeNull();
      expect(el.getAttribute("stroke")).toBeNull();
    }
    const frame = container.querySelector("[data-slot='key-frame']")!;
    const classes = Array.from(frame.querySelectorAll("*")).flatMap((el) => classesOf(el));
    expect(classes).toEqual(
      expect.arrayContaining([
        "fill-keyframe-ground",
        "fill-keyframe-floor",
        "stroke-keyframe-floor-line",
        "stroke-body-line",
        "stroke-ghost-body",
        "stroke-club",
        "fill-ball",
      ]),
    );
  });
});

describe("Mock mode label", () => {
  it("shows Mock mode in the closing band when /api/config says so", async () => {
    const { container, fetchMock } = renderLanding(true);
    const label = await screen.findByText("Mock mode");
    expect(classesOf(label)).toEqual(expect.arrayContaining(["type-meta", "text-ink-on-dark-2"]));
    expect(container.querySelector("[data-slot='closing']")!.contains(label)).toBe(true);
    expect(fetchMock).toHaveBeenCalledWith("/api/config", expect.objectContaining({ method: "GET" }));
  });

  it("shows no Mock mode label when mock_mode is false", async () => {
    const { client } = renderLanding(false);
    await waitFor(() => expect(client.getQueryState(queryKeys.config)?.status).toBe("success"));
    expect(screen.queryByText("Mock mode")).toBeNull();
  });
});
