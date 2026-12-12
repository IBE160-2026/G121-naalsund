import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DELETE_ANALYSIS_COPY, DeleteAnalysisSheet } from "./delete-analysis-sheet";

afterEach(() => {
  cleanup();
});

const TITLE = "Delete this analysis?";

function Harness({ busy = false, failed = false, onConfirm = vi.fn() }: { busy?: boolean; failed?: boolean; onConfirm?: () => void }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setOpen(true)}>
        open
      </button>
      <DeleteAnalysisSheet open={open} onOpenChange={setOpen} busy={busy} failed={failed} onConfirm={onConfirm} />
    </>
  );
}

async function openSheet(props: Parameters<typeof Harness>[0] = {}) {
  const user = userEvent.setup();
  const view = render(<Harness {...props} />);
  const opener = screen.getByRole("button", { name: "open" });
  await user.click(opener);
  const dialog = await screen.findByRole("dialog", { name: TITLE });
  return { user, opener, dialog, ...view };
}

describe("DeleteAnalysisSheet", () => {
  it("has the approved copy", () => {
    expect(DELETE_ANALYSIS_COPY).toEqual({
      title: "Delete this analysis?",
      description: "Its result and key frames are removed. The swing clip stays in your swing library.",
      confirm: "Delete analysis",
      cancel: "Cancel",
      failed: "Couldn't delete. Nothing was removed. Try again.",
    });
  });

  it("shows the title, the consequences and a dark 'Delete analysis' above a secondary 'Cancel'; focus on the title", async () => {
    const { dialog } = await openSheet();
    expect(within(dialog).getByText(DELETE_ANALYSIS_COPY.description)).toBeTruthy();
    const buttons = within(dialog).getAllByRole("button");
    expect(buttons.map((b) => b.textContent)).toEqual(["Delete analysis", "Cancel"]);
    expect(buttons[0].getAttribute("data-variant")).toBe("dark");
    expect(buttons[1].getAttribute("data-variant")).toBe("secondary");
    expect(buttons[0].parentElement?.getAttribute("data-slot")).toBe("sheet-actions");
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole("heading", { name: TITLE })));
  });

  it("'Delete analysis' calls onConfirm", async () => {
    const onConfirm = vi.fn();
    const { user, dialog } = await openSheet({ onConfirm });
    await user.click(within(dialog).getByRole("button", { name: "Delete analysis" }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });

  it("Cancel closes, and focus returns to the opener", async () => {
    const { user, opener, dialog } = await openSheet();
    await user.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(opener));
  });

  it("Esc closes", async () => {
    const { user } = await openSheet();
    await user.keyboard("{Escape}");
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("while busy: both actions disabled and Esc does not close", async () => {
    const { user, dialog } = await openSheet({ busy: true });
    for (const button of within(dialog).getAllByRole("button")) expect(button.hasAttribute("disabled")).toBe(true);
    expect(dialog.getAttribute("aria-busy")).toBe("true");
    await user.keyboard("{Escape}");
    expect(screen.getByRole("dialog", { name: TITLE })).toBeTruthy();
  });

  it("a failure shows the failure line under the actions, and the actions stay enabled", async () => {
    const { dialog } = await openSheet({ failed: true });
    const alert = within(dialog).getByRole("alert");
    expect(alert.textContent).toContain(DELETE_ANALYSIS_COPY.failed);
    const confirm = within(dialog).getByRole("button", { name: "Delete analysis" });
    expect(confirm.compareDocumentPosition(alert) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(confirm.hasAttribute("disabled")).toBe(false);
  });
});
