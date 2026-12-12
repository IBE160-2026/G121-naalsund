// `/guide`: the overview page and its title.
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import GuidePage, { metadata } from "./page";

afterEach(cleanup);

describe("/guide", () => {
  it("renders the overview with the filming-guide title", () => {
    render(<GuidePage />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Film a readable swing");
    expect(metadata.title).toBe("Filming guide · AIcoach");
  });
});
