// @vitest-environment node
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";
import { parse } from "yaml";

import { cn, TYPOGRAPHY_TOKENS } from "./utils";

const DESIGN_MD = path.resolve(
  __dirname,
  "../../../docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/DESIGN.md",
);

describe("cn", () => {
  it("knows exactly the DESIGN.md typography token names", () => {
    const frontmatter = /^---\r?\n([\s\S]*?)\r?\n---/.exec(fs.readFileSync(DESIGN_MD, "utf8"))![1];
    const keys = Object.keys((parse(frontmatter) as { typography: object }).typography);
    expect([...TYPOGRAPHY_TOKENS].sort()).toEqual(keys.sort());
  });

  it("treats text-<token> as a font size, so a text colour does not drop it", () => {
    expect(cn("text-label", "text-ink")).toBe("text-label text-ink");
    expect(cn("text-label", "text-meta")).toBe("text-meta");
    expect(cn("text-ink", "text-ink-2")).toBe("text-ink-2");
  });

  it("keeps only the last type-<token>", () => {
    expect(cn("type-meta", "type-button")).toBe("type-button");
    expect(cn("type-meta text-ink-2", "type-label")).toBe("text-ink-2 type-label");
  });

  it("keeps only the last rounded-<token>", () => {
    expect(cn("rounded-frame", "rounded-lg")).toBe("rounded-lg");
    expect(cn("rounded-pin p-2", "rounded-device")).toBe("p-2 rounded-device");
  });

  it("still joins conditionals like clsx", () => {
    expect(cn("a", false, null, undefined, ["b"], { c: true, d: false })).toBe("a b c");
  });
});
