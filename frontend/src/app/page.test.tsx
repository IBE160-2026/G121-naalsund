import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import Home from "./page";

describe("Home placeholder", () => {
  it("renders the AIcoach heading", () => {
    render(<Home />);
    expect(screen.getByRole("heading", { level: 1, name: "AIcoach" })).toBeTruthy();
  });
});
