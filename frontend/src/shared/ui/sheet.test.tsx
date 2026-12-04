import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it } from "vitest";

import { Button } from "./button";
import { SWIPE_CLOSE_PX, Sheet } from "./sheet";

afterEach(cleanup);

const classesOf = (el: Element) => el.getAttribute("class")?.split(/\s+/) ?? [];

type HarnessProps = { name?: string; busy?: boolean; hideTitle?: boolean; initialFocus?: "title" };

/** An opener button plus a sheet with one action that closes it. */
function Harness({ name = "A", busy = false, hideTitle = false, initialFocus }: HarnessProps) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        Open {name}
      </button>
      <span data-testid={`state-${name}`}>{open ? "open" : "closed"}</span>
      <Sheet
        open={open}
        onOpenChange={setOpen}
        title={`Sheet ${name}`}
        hideTitle={hideTitle}
        busy={busy}
        initialFocus={initialFocus}
        description="This cannot be undone."
        actions={
          <>
            <Button variant="dark" onClick={() => setOpen(false)}>
              Confirm {name}
            </Button>
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Cancel {name}
            </Button>
          </>
        }
      />
    </>
  );
}

async function openSheet(name = "A") {
  const user = userEvent.setup();
  const opener = screen.getByRole("button", { name: `Open ${name}` });
  await user.click(opener);
  const dialog = await screen.findByRole("dialog", { name: `Sheet ${name}` });
  return { user, opener, dialog };
}

const stateOf = (name = "A") => screen.getByTestId(`state-${name}`).textContent;

describe("Sheet", () => {
  it("is a labelled modal dialog with the bottom-sheet markup", async () => {
    render(<Harness />);
    const { dialog } = await openSheet();
    expect(dialog.getAttribute("aria-modal")).toBe("true");
    expect(classesOf(dialog)).toEqual(
      expect.arrayContaining(["bg-card", "rounded-t-lg", "fixed", "bottom-0", "w-full", "md:max-w-[480px]", "max-h-dvh"]),
    );
    const handle = dialog.querySelector("[data-slot='sheet-handle']")!;
    expect(handle.getAttribute("aria-hidden")).toBe("true");
    expect(classesOf(handle)).toEqual(expect.arrayContaining(["h-[5px]", "w-10", "bg-hairline"]));
    const title = screen.getByText("Sheet A");
    expect(classesOf(title)).toContain("type-panel-title");
    expect(classesOf(title)).toContain("text-ink");
    expect(classesOf(title)).not.toContain("sr-only");
    expect(classesOf(screen.getByText("This cannot be undone."))).toContain("text-ink-2");
    const actions = dialog.querySelector("[data-slot='sheet-actions']")!;
    expect(classesOf(actions)).toEqual(expect.arrayContaining(["flex-col", "*:w-full"]));
    expect(actions.querySelectorAll("button")).toHaveLength(2);
    const body = dialog.querySelector("[data-slot='sheet-body']")!;
    expect(classesOf(body)).toContain("overflow-y-auto");
    const scrim = document.querySelector("[data-slot='sheet-scrim']")!;
    expect(classesOf(scrim)).toEqual(expect.arrayContaining(["bg-scrim", "fixed", "inset-0"]));
  });

  it("can hide its title visually while it still labels the dialog", async () => {
    render(<Harness hideTitle />);
    await openSheet();
    expect(classesOf(screen.getByText("Sheet A"))).toContain("sr-only");
  });

  it("moves focus in, traps it, and returns it to the opener on close", async () => {
    render(<Harness />);
    const { user, opener, dialog } = await openSheet();
    await waitFor(() => expect(dialog.contains(document.activeElement)).toBe(true));
    const visited = new Set<string>();
    for (let i = 0; i < 5; i += 1) {
      await user.tab();
      // Base UI focus guards hand focus back into the dialog (one frame later in jsdom).
      await waitFor(() => expect(dialog.contains(document.activeElement)).toBe(true));
      visited.add(document.activeElement?.textContent ?? "");
    }
    expect([...visited]).toEqual(expect.arrayContaining(["Confirm A", "Cancel A"]));
    await user.click(screen.getByRole("button", { name: "Cancel A" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(opener));
  });

  it("by default focuses the first action and leaves the title out of the tab order", async () => {
    render(<Harness />);
    await openSheet();
    await waitFor(() => expect(document.activeElement?.textContent).toBe("Confirm A"));
    expect(screen.getByRole("heading", { name: "Sheet A" }).hasAttribute("tabindex")).toBe(false);
  });

  it('with initialFocus="title" focuses the title on open, then Tab walks the actions in order', async () => {
    render(<Harness initialFocus="title" />);
    const { user, opener } = await openSheet();
    const title = screen.getByRole("heading", { name: "Sheet A" });
    expect(title.getAttribute("tabindex")).toBe("-1");
    await waitFor(() => expect(document.activeElement).toBe(title));
    await user.tab();
    expect(document.activeElement?.textContent).toBe("Confirm A");
    await user.tab();
    expect(document.activeElement?.textContent).toBe("Cancel A");
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(opener));
  });

  it("closes on Esc and returns focus", async () => {
    render(<Harness />);
    const { user, opener } = await openSheet();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(stateOf()).toBe("closed");
    await waitFor(() => expect(document.activeElement).toBe(opener));
  });

  it("closes on a scrim tap", async () => {
    render(<Harness />);
    const { user } = await openSheet();
    await user.click(document.querySelector("[data-slot='sheet-scrim']")!);
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("closes on a mouse drag down the handle of 80px or more, not less", async () => {
    render(<Harness />);
    const { dialog } = await openSheet();
    const handle = dialog.querySelector("[data-slot='sheet-handle']")!;
    fireEvent.pointerDown(handle, { clientY: 100, pointerType: "mouse" });
    fireEvent.pointerUp(dialog, { clientY: 100 + SWIPE_CLOSE_PX - 1, pointerType: "mouse" });
    expect(stateOf()).toBe("open");
    fireEvent.pointerDown(handle, { clientY: 100, pointerType: "mouse" });
    fireEvent.pointerUp(dialog, { clientY: 100 + SWIPE_CLOSE_PX, pointerType: "mouse" });
    expect(stateOf()).toBe("closed");
  });

  it("does not close on a mouse drag that starts on the body text (text selection, scrollbar)", async () => {
    render(<Harness />);
    const { dialog } = await openSheet();
    fireEvent.pointerDown(screen.getByText("This cannot be undone."), { clientY: 100, pointerType: "mouse" });
    fireEvent.pointerUp(dialog, { clientY: 100 + SWIPE_CLOSE_PX + 50, pointerType: "mouse" });
    expect(stateOf()).toBe("open");
  });

  it("closes on a touch swipe down", async () => {
    render(<Harness />);
    const { dialog } = await openSheet();
    fireEvent.touchStart(dialog, { touches: [{ clientY: 200 }] });
    fireEvent.touchEnd(dialog, { changedTouches: [{ clientY: 200 + SWIPE_CLOSE_PX + 20 }] });
    expect(stateOf()).toBe("closed");
  });

  it("stays open on Esc, scrim tap and swipe while busy; its own action still closes it", async () => {
    render(<Harness busy />);
    const { user, dialog } = await openSheet();
    await user.keyboard("{Escape}");
    await user.click(document.querySelector("[data-slot='sheet-scrim']")!);
    fireEvent.pointerDown(dialog.querySelector("[data-slot='sheet-handle']")!, { clientY: 0, pointerType: "mouse" });
    fireEvent.pointerUp(dialog, { clientY: 300, pointerType: "mouse" });
    fireEvent.touchStart(dialog, { touches: [{ clientY: 0 }] });
    fireEvent.touchEnd(dialog, { changedTouches: [{ clientY: 300 }] });
    expect(stateOf()).toBe("open");
    expect(screen.getByRole("dialog").getAttribute("aria-busy")).toBe("true");
    await user.click(screen.getByRole("button", { name: "Confirm A" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("never stacks: opening a second sheet closes the first", async () => {
    // B opens programmatically (e.g. after a timer) while A is open: A must close.
    function Second() {
      const [open, setOpen] = useState(false);
      return (
        <>
          <button type="button" data-testid="open-b" onClick={() => setOpen(true)} />
          <span data-testid="state-B">{open ? "open" : "closed"}</span>
          <Sheet open={open} onOpenChange={setOpen} title="Sheet B" />
        </>
      );
    }
    render(
      <>
        <Harness />
        <Second />
      </>,
    );
    await openSheet("A");
    act(() => screen.getByTestId("open-b").click());
    await screen.findByRole("dialog", { name: "Sheet B" });
    expect(stateOf("A")).toBe("closed");
    expect(stateOf("B")).toBe("open");
    await waitFor(() => expect(screen.getAllByRole("dialog")).toHaveLength(1));
  });
});
