import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { LANDING_HEADER_LINKS, LandingHeader } from ".";

afterEach(cleanup);

describe("LandingHeader", () => {
  it("shows the wordmark linking home, then the Main nav with the four landing links in order", () => {
    render(<LandingHeader />);
    const header = screen.getByRole("banner");
    const home = within(header).getByRole("link", { name: "AIcoach" });
    expect(home.getAttribute("href")).toBe("/");
    expect(home.querySelector(".type-wordmark")).not.toBeNull();

    const nav = within(header).getByRole("navigation", { name: "Main" });
    const links = within(nav).getAllByRole("link");
    expect(links.map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["How it works", "#how-it-works"],
      ["When it says no", "#when-it-says-no"],
      ["Sign in", "/signin"],
      ["Create account", "/signup"],
    ]);
    // The wordmark comes before the nav in the DOM (tab order = reading order).
    expect(home.compareDocumentPosition(nav) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("gives every link a 44px hit area and makes Create account the clay pill", () => {
    render(<LandingHeader />);
    for (const link of screen.getAllByRole("link")) {
      const classes = link.className.split(" ");
      expect(classes.some((c) => c === "min-h-11" || c === "h-11")).toBe(true);
    }
    const cta = screen.getByRole("link", { name: "Create account" }).className.split(" ");
    expect(cta).toEqual(expect.arrayContaining(["bg-clay", "text-on-clay", "rounded-full", "h-11"]));
    const signIn = screen.getByRole("link", { name: "Sign in" }).className.split(" ");
    expect(signIn).not.toContain("bg-clay");
  });

  it("hides only the two in-page anchors below 768px", () => {
    render(<LandingHeader />);
    const item = (name: string) => screen.getByRole("link", { name }).closest("li")!.className.split(" ");
    expect(item("How it works")).toEqual(expect.arrayContaining(["hidden", "md:block"]));
    expect(item("When it says no")).toEqual(expect.arrayContaining(["hidden", "md:block"]));
    expect(item("Sign in")).not.toContain("hidden");
    expect(item("Create account")).not.toContain("hidden");
    expect(LANDING_HEADER_LINKS).toHaveLength(4);
  });

  it("takes its links from the links slot (for the public filming guide)", () => {
    render(
      <LandingHeader
        links={[
          { href: "/", label: "Home" },
          { href: "/signup", label: "Create account", variant: "primary" },
        ]}
        end={<span>extra</span>}
      />,
    );
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getAllByRole("link").map((a) => a.textContent)).toEqual(["Home", "Create account"]);
    expect(screen.getByText("extra")).toBeTruthy();
  });
});
