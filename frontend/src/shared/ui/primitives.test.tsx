import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Button } from "./button";
import { Checkbox } from "./checkbox";
import { InlineMessage } from "./inline-message";
import { Input } from "./input";
import { LoadFailed } from "./load-failed";
import { Placeholder, RADIUS_PX } from "./placeholder";

afterEach(cleanup);

const classesOf = (el: Element) => el.getAttribute("class")?.split(/\s+/) ?? [];

describe("InlineMessage", () => {
  it("renders one line of ink text with a small confidence-low × for errors", () => {
    render(<InlineMessage id="m">Enter a valid email address.</InlineMessage>);
    const message = screen.getByRole("alert");
    expect(message.id).toBe("m");
    expect(message.textContent).toBe("×Enter a valid email address.");
    expect(classesOf(message)).toEqual(expect.arrayContaining(["type-body", "text-ink"]));
    const mark = message.querySelector("[data-slot='inline-message-mark']")!;
    expect(mark.getAttribute("aria-hidden")).toBe("true");
    expect(mark.textContent).toBe("×");
    expect(classesOf(mark)).toContain("text-confidence-low");
    expect(message.className).not.toMatch(/\bbg-/);
  });

  it("uses a medium-coloured ! for the warning variant", () => {
    render(<InlineMessage variant="warning">Low frame rate.</InlineMessage>);
    const mark = screen.getByRole("alert").querySelector("[data-slot='inline-message-mark']")!;
    expect(mark.textContent).toBe("!");
    expect(classesOf(mark)).toContain("text-confidence-medium");
    expect(classesOf(mark)).not.toContain("text-confidence-low");
  });
});

describe("Input", () => {
  it("puts the label above a 50px card field with a hairline border", () => {
    render(<Input label="Email" />);
    const input = screen.getByLabelText("Email");
    const label = screen.getByText("Email");
    expect(label.compareDocumentPosition(input) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(classesOf(label)).toContain("type-label-sm");
    expect(classesOf(input)).toEqual(
      expect.arrayContaining(["h-[50px]", "bg-card", "border", "border-hairline", "rounded-sm", "type-body"]),
    );
    expect(input.getAttribute("aria-invalid")).toBeNull();
    expect(input.getAttribute("aria-describedby")).toBeNull();
  });

  it("shows an error as the inline message wired with aria-invalid and aria-describedby", () => {
    render(<Input id="e" label="Email" error="Enter a valid email address." aria-describedby="other" />);
    const input = screen.getByLabelText("Email");
    expect(input.getAttribute("aria-invalid")).toBe("true");
    expect(input.getAttribute("aria-describedby")).toBe("other e-error");
    expect(document.getElementById("e-error")?.textContent).toContain("Enter a valid email address.");
  });

  it("shows no error while typing; an error on submit; and clears it on change", async () => {
    function Form() {
      const [value, setValue] = useState("");
      const [error, setError] = useState<string>();
      return (
        <form
          noValidate
          onSubmit={(e) => {
            e.preventDefault();
            setError(value.includes("@") ? undefined : "Enter a valid email address.");
          }}
        >
          <Input
            label="Email"
            value={value}
            error={error}
            onChange={(e) => {
              setValue(e.target.value);
              setError(undefined);
            }}
          />
          <Button type="submit">Go</Button>
        </form>
      );
    }
    const user = userEvent.setup();
    render(<Form />);
    await user.type(screen.getByLabelText("Email"), "nope");
    expect(screen.queryByRole("alert")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Go" }));
    expect(screen.getByRole("alert").textContent).toContain("Enter a valid email address.");
    expect(screen.getByLabelText("Email").getAttribute("aria-invalid")).toBe("true");
    await user.type(screen.getByLabelText("Email"), "x");
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByLabelText("Email").getAttribute("aria-invalid")).toBeNull();
  });
});

describe("Checkbox", () => {
  const consent = "I understand that every swing clip I send is stored in my swing library.";

  it("is a native 22px checkbox, unticked by default, with a 44px label target", () => {
    render(<Checkbox label={consent} />);
    const box = screen.getByRole("checkbox", { name: consent }) as HTMLInputElement;
    expect(box.tagName).toBe("INPUT");
    expect(box.type).toBe("checkbox");
    expect(box.checked).toBe(false);
    expect(classesOf(box)).toEqual(
      expect.arrayContaining(["size-[22px]", "appearance-none", "rounded-pin", "bg-card", "border-[1.4px]", "border-ink-2", "checked:bg-ink"]),
    );
    const target = box.closest("label")!;
    expect(classesOf(target)).toEqual(expect.arrayContaining(["min-h-11", "min-w-11"]));
    expect(classesOf(screen.getByText(consent))).toEqual(expect.arrayContaining(["type-body", "text-ink"]));
  });

  it("toggles with Space and with a click on the label", async () => {
    const user = userEvent.setup();
    render(<Checkbox label={consent} />);
    const box = screen.getByRole("checkbox") as HTMLInputElement;
    box.focus();
    await user.keyboard(" ");
    expect(box.checked).toBe(true);
    await user.keyboard(" ");
    expect(box.checked).toBe(false);
    await user.click(screen.getByText(consent));
    expect(box.checked).toBe(true);
  });

  it("renders its error under the box, wired with aria-describedby", () => {
    render(<Checkbox id="c" label={consent} error="Tick the box to create your account." />);
    const box = screen.getByRole("checkbox");
    expect(box.getAttribute("aria-invalid")).toBe("true");
    expect(box.getAttribute("aria-describedby")).toBe("c-error");
    expect(screen.getByRole("alert").id).toBe("c-error");
  });
});

describe("Button with a describing meta line", () => {
  it("disabled primary points aria-describedby at the meta line", async () => {
    render(
      <>
        <Button disabled aria-describedby="hint">
          Create account
        </Button>
        <p id="hint">Tick the box to create your account.</p>
      </>,
    );
    const button = screen.getByRole("button", { name: "Create account" }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    expect(classesOf(button)).toContain("bg-paper-2");
    expect(document.getElementById(button.getAttribute("aria-describedby")!)?.textContent).toBe(
      "Tick the box to create your account.",
    );
  });
});

describe("Placeholder", () => {
  const border = (box: Element) => box.querySelector("[data-slot='placeholder-outline'] rect")!;

  it("is a paper box with a centred meta label and a 1.4px dashed hairline stroke, dash 5 4", () => {
    render(<Placeholder label="Drop zone" className="h-[240px]" />);
    const box = screen.getByText("Drop zone").closest("[data-slot='placeholder']")!;
    expect(classesOf(box)).toEqual(
      expect.arrayContaining(["bg-paper", "rounded-frame", "type-meta", "text-ink-2", "h-[240px]", "relative"]),
    );
    // The pattern lives on the SVG rect: a CSS dashed border cannot set it.
    expect(classesOf(box)).not.toContain("border-dashed");
    const svg = box.querySelector("[data-slot='placeholder-outline']")!;
    expect(svg.getAttribute("aria-hidden")).toBe("true");
    expect(classesOf(svg)).toEqual(
      expect.arrayContaining(["absolute", "top-[0.7px]", "left-[0.7px]", "size-[calc(100%-1.4px)]", "pointer-events-none"]),
    );
    const rect = border(box);
    expect(rect.getAttribute("stroke-dasharray")).toBe("5 4");
    expect(rect.getAttribute("stroke-width")).toBe("1.4");
    expect(classesOf(rect)).toEqual(["fill-none", "stroke-hairline"]);
    expect(rect.getAttribute("rx")).toBe("9.3"); // rounded-frame 10px minus half the stroke
    expect(box.getAttribute("aria-hidden")).toBeNull();
  });

  it("keeps the caller's radius token on the stroke", () => {
    const { container } = render(<Placeholder label="Drop zone" className="rounded-lg" />);
    const box = container.querySelector("[data-slot='placeholder']")!;
    expect(classesOf(box)).toContain("rounded-lg");
    expect(classesOf(box)).not.toContain("rounded-frame");
    expect(border(box).getAttribute("rx")).toBe("17.3");
  });

  it("is hidden from assistive tech without a label", () => {
    const { container } = render(<Placeholder className="h-[63px]" />);
    expect(container.querySelector("[data-slot='placeholder']")?.getAttribute("aria-hidden")).toBe("true");
  });

  it("knows the radius tokens of globals.css", async () => {
    const fs = await import("node:fs");
    const path = await import("node:path");
    const css = fs.readFileSync(path.resolve(__dirname, "../../app/globals.css"), "utf8");
    for (const [name, px] of Object.entries(RADIUS_PX)) {
      expect(css).toContain(`--radius-${name}: ${px}px;`);
    }
  });
});

describe("LoadFailed", () => {
  it("shows the load-failure line with a secondary Try again that retries", async () => {
    const onRetry = vi.fn();
    const user = userEvent.setup();
    render(<LoadFailed onRetry={onRetry} />);
    expect(screen.getByRole("alert").textContent).toBe("×Couldn't load this. Try again.");
    const button = screen.getByRole("button", { name: "Try again" });
    expect(button.getAttribute("data-variant")).toBe("secondary");
    await user.click(button);
    expect(onRetry).toHaveBeenCalledTimes(1);
  });
});
