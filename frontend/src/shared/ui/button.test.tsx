import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Button } from "./button";

afterEach(cleanup);

const classesOf = (el: HTMLElement) => el.className.split(/\s+/);

describe("Button", () => {
  it("renders a native type=button clay primary by default", () => {
    render(<Button>Go</Button>);
    const button = screen.getByRole("button", { name: "Go" });
    expect(button.tagName).toBe("BUTTON");
    expect(button.getAttribute("type")).toBe("button");
    expect(classesOf(button)).toEqual(
      expect.arrayContaining(["bg-clay", "text-on-clay", "rounded-full", "h-14", "md:h-13", "type-button"]),
    );
    expect(classesOf(button)).not.toContain("bg-paper-2");
  });

  it("lets the caller override the type", () => {
    render(<Button type="submit">Create account</Button>);
    expect(screen.getByRole("button").getAttribute("type")).toBe("submit");
  });

  it("disables the primary natively with paper-2 / ink-2 and fires no click", async () => {
    const onClick = vi.fn();
    render(
      <Button disabled onClick={onClick}>
        Create account
      </Button>,
    );
    const button = screen.getByRole("button", { name: "Create account" }) as HTMLButtonElement;
    expect(button.disabled).toBe(true);
    expect(button.hasAttribute("disabled")).toBe(true);
    expect(classesOf(button)).toEqual(expect.arrayContaining(["bg-paper-2", "text-ink-2", "rounded-full", "type-button"]));
    expect(classesOf(button)).not.toContain("bg-clay");
    await userEvent.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });

  it("fires a click when enabled", async () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Go</Button>);
    await userEvent.click(screen.getByRole("button"));
    expect(onClick).toHaveBeenCalledTimes(1);
  });

  it("renders the secondary variant on card with a 1.4px ink border at 52px", () => {
    render(<Button variant="secondary">Read the filming guide</Button>);
    const button = screen.getByRole("button");
    expect(classesOf(button)).toEqual(
      expect.arrayContaining(["bg-card", "text-ink", "border-[1.4px]", "border-ink", "h-13", "rounded-full", "type-button"]),
    );
    expect(classesOf(button)).not.toContain("bg-clay");
  });

  it("renders the dark variant on ink at 44px", () => {
    render(<Button variant="dark">New swing</Button>);
    const button = screen.getByRole("button");
    expect(classesOf(button)).toEqual(
      expect.arrayContaining(["bg-ink", "text-ink-on-dark", "h-11", "rounded-full", "type-button"]),
    );
    expect(classesOf(button)).not.toContain("bg-clay");
  });

  it("merges a caller className", () => {
    render(<Button className="w-full">Go</Button>);
    expect(classesOf(screen.getByRole("button"))).toEqual(expect.arrayContaining(["w-full", "bg-clay"]));
  });
});
