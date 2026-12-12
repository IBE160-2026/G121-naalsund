import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { CoachMessage, CollapsedSystemLine, DisabledComposer, PlayerMessage, PoliteAnnouncer, TypingIndicator, clipLength } from ".";

afterEach(cleanup);

const classesOf = (el: Element) => el.getAttribute("class")?.split(/\s+/) ?? [];

describe("CoachMessage", () => {
  it("shows the mark, an italic clay 'Coach', the time and a Newsreader body with no bubble", () => {
    const { container } = render(<CoachMessage time="18:03">Watching now.</CoachMessage>);
    expect(container.querySelector("svg[aria-hidden='true']")).not.toBeNull();
    expect(classesOf(screen.getByText("Coach"))).toEqual(expect.arrayContaining(["type-coach-name", "text-clay"]));
    expect(screen.getByText("18:03")).toBeTruthy();
    const body = screen.getByText("Watching now.");
    expect(classesOf(body)).toContain("type-coach-body");
    expect(classesOf(body)).not.toContain("bg-ink");
    expect(container.querySelector("[role='status'], [aria-live]")).toBeNull();
  });
});

describe("PlayerMessage", () => {
  it("is right-aligned with 'You · time' above an ink bubble", () => {
    const { container } = render(<PlayerMessage time="09:05">Hello</PlayerMessage>);
    const root = container.querySelector("[data-slot='player-message']")!;
    expect(classesOf(root)).toContain("items-end");
    expect(screen.getByText("You · 09:05")).toBeTruthy();
    expect(classesOf(screen.getByText("Hello").parentElement!)).toEqual(
      expect.arrayContaining(["bg-ink", "max-w-[384px]"]),
    );
  });

  it("echoes a clip as file name + length in mono, never fps", () => {
    const { container } = render(<PlayerMessage time="18:03" echo={{ fileName: "7-iron_dtl.mov", durationMs: 3800 }} />);
    expect(screen.getByText("7-iron_dtl.mov")).toBeTruthy();
    expect(classesOf(screen.getByText("3.8 s"))).toContain("type-mono-meta");
    expect(container.textContent).not.toMatch(/fps/i);
  });

  it("shows the upload echo with a thumbnail and a 4px clay progress bar, never fps", () => {
    const { container } = render(
      <PlayerMessage
        time="18:03"
        echo={{ fileName: "swing.MOV", durationMs: 3800, thumbnailUrl: "data:image/jpeg;base64,AAAA", progress: 0.42 }}
      />,
    );
    const thumb = container.querySelector("[data-slot='clip-echo-thumbnail']")!;
    expect(thumb.querySelector("img")?.getAttribute("src")).toBe("data:image/jpeg;base64,AAAA");
    expect(classesOf(thumb)).toContain("bg-keyframe-ground");
    const bar = screen.getByRole("progressbar", { name: "Sending clip" });
    expect(bar.getAttribute("aria-valuenow")).toBe("42");
    expect(classesOf(bar)).toEqual(expect.arrayContaining(["h-[4px]", "bottom-0", "absolute"]));
    expect(classesOf(bar.firstElementChild!)).toContain("bg-clay");
    expect((bar.firstElementChild as HTMLElement).style.width).toBe("42%");
    expect(screen.getByText("3.8 s")).toBeTruthy();
    expect(container.textContent).not.toMatch(/fps/i);
  });

  it("draws an empty keyframe-ground box when the thumbnail is unknown, and leaves out an unknown length", () => {
    const { container } = render(
      <PlayerMessage time="18:03" echo={{ fileName: "hevc.mov", durationMs: null, thumbnailUrl: null }} />,
    );
    const thumb = container.querySelector("[data-slot='clip-echo-thumbnail']")!;
    expect(thumb.querySelector("img")).toBeNull();
    expect(container.querySelector("[data-slot='clip-echo-length']")).toBeNull();
    expect(screen.queryByRole("progressbar")).toBeNull();
  });

  it("has no thumbnail slot when the echo has no thumbnail field (the 3.5 thread)", () => {
    const { container } = render(<PlayerMessage time="18:03" echo={{ fileName: "a.mov", durationMs: 1000 }} />);
    expect(container.querySelector("[data-slot='clip-echo-thumbnail']")).toBeNull();
  });

  it("formats lengths with one decimal", () => {
    expect(clipLength(3800)).toBe("3.8 s");
    expect(clipLength(15000)).toBe("15.0 s");
    expect(clipLength(4049)).toBe("4.0 s");
  });
});

describe("TypingIndicator", () => {
  it("shows the mark, three hidden dots and the italic line, not in a live region", () => {
    const { container } = render(<TypingIndicator />);
    const dots = container.querySelector("[data-slot='typing-dots']")!;
    expect(dots.getAttribute("aria-hidden")).toBe("true");
    expect(dots.children).toHaveLength(3);
    expect(classesOf(screen.getByText("Coach is watching your swing…"))).toContain("italic");
    expect(container.querySelector("[role='status'], [aria-live]")).toBeNull();
  });
});

describe("TypingIndicator without a label (the chat, Story 6.5)", () => {
  it("shows the mark and the dots only, no text", () => {
    const { container } = render(<TypingIndicator label={null} />);
    expect(container.querySelector("[data-slot='typing-dots']")).not.toBeNull();
    expect(container.textContent).toBe("");
  });
});

describe("DisabledComposer with its own line (Story 6.5)", () => {
  it("shows the given text and id", () => {
    render(<DisabledComposer id="c" text="The coach can't answer questions right now." />);
    const line = screen.getByText("The coach can't answer questions right now.");
    expect(line.id).toBe("c");
    expect(line.getAttribute("aria-disabled")).toBe("true");
  });
});

describe("PoliteAnnouncer", () => {
  it("is one visually hidden polite status region with the latest message", () => {
    const { rerender } = render(<PoliteAnnouncer message="" />);
    const region = screen.getByRole("status");
    expect(region.getAttribute("aria-live")).toBe("polite");
    expect(classesOf(region)).toContain("sr-only");
    expect(region.textContent).toBe("");
    rerender(<PoliteAnnouncer message="Pose done. 1 of 5." />);
    expect(screen.getByRole("status").textContent).toBe("Pose done. 1 of 5.");
  });
});

describe("DisabledComposer", () => {
  it("is the one disabled line, not an input", () => {
    const { container } = render(<DisabledComposer />);
    const line = screen.getByText("You can ask the coach once the result is ready.");
    expect(line.getAttribute("aria-disabled")).toBe("true");
    expect(classesOf(line)).toEqual(expect.arrayContaining(["bg-paper-2", "text-ink-2"]));
    expect(container.querySelector("input, textarea, button")).toBeNull();
  });
});

describe("CollapsedSystemLine", () => {
  it("is a 40px paper-2 pill that folds its children; Show/Hide expands and folds them in place", async () => {
    const { container } = render(
      <CollapsedSystemLine summary="Clip received · a.mov · 3.8 s · analysed in 41 s">
        <p>Folded request</p>
      </CollapsedSystemLine>,
    );
    const pill = container.querySelector("[data-slot='collapsed-system-line-pill']")!;
    expect(classesOf(pill)).toEqual(expect.arrayContaining(["h-[40px]", "bg-paper-2", "rounded-full"]));
    expect(screen.getByText("Clip received · a.mov · 3.8 s · analysed in 41 s")).toBeTruthy();
    expect(screen.queryByText("Folded request")).toBeNull();
    const toggle = screen.getByRole("button", { name: "Show" });
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
    expect(classesOf(toggle)).toEqual(expect.arrayContaining(["h-11", "min-w-11"]));
    await act(async () => toggle.click());
    const hide = screen.getByRole("button", { name: "Hide" });
    expect(hide.getAttribute("aria-expanded")).toBe("true");
    const content = screen.getByText("Folded request").parentElement!;
    expect(hide.getAttribute("aria-controls")).toBe(content.id);
    // In place: the content follows the pill inside the same line.
    expect(content.previousElementSibling).toBe(pill);
    await act(async () => hide.click());
    expect(screen.queryByText("Folded request")).toBeNull();
    expect(screen.getByRole("button", { name: "Show" }).getAttribute("aria-expanded")).toBe("false");
    expect(container.querySelector("[role='status'], [aria-live]")).toBeNull();
  });
});
