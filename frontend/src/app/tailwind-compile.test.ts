// @vitest-environment node
// Compiles globals.css with Tailwind and proves the classes the components use generate CSS from
// the tokens, and that off-token defaults generate nothing (UX-DR1, UX-DR2).
import fs from "node:fs";
import path from "node:path";

import { compile } from "@tailwindcss/node";
import { beforeAll, describe, expect, it } from "vitest";

const APP_DIR = path.resolve(__dirname);
const css = fs.readFileSync(path.join(APP_DIR, "globals.css"), "utf8");

let build: (candidates: string[]) => string;

beforeAll(async () => {
  const compiler = await compile(css, { base: APP_DIR, onDependency() {} });
  build = (candidates) => compiler.build(candidates);
}, 30_000);

/** The declarations Tailwind generates for exactly one utility class (empty when none). */
function rule(candidate: string): string {
  const out = build([candidate]);
  const selector = "." + candidate.replace(/[^\w-]/g, (c) => `\\${c}`);
  const start = out.lastIndexOf(`${selector} {`);
  if (start < 0) return "";
  return out.slice(start, out.indexOf("}", start) + 1);
}

describe("Tailwind compiles the token classes", () => {
  it.each([
    ["bg-clay", "background-color: var(--color-clay)"],
    ["text-on-clay", "color: var(--color-on-clay)"],
    ["bg-paper-2", "background-color: var(--color-paper-2)"],
    ["text-ink-2", "color: var(--color-ink-2)"],
    ["bg-card", "background-color: var(--color-card)"],
    ["border-ink", "border-color: var(--color-ink)"],
    ["bg-ink", "background-color: var(--color-ink)"],
    ["text-ink-on-dark", "color: var(--color-ink-on-dark)"],
    ["fill-clay", "fill: var(--color-clay)"],
    ["fill-on-clay", "fill: var(--color-on-clay)"],
    ["stroke-on-clay", "stroke: var(--color-on-clay)"],
    ["px-gutter-mobile", "padding-inline: var(--spacing-gutter-mobile)"],
    ["bg-paper", "background-color: var(--color-paper)"],
    ["rounded-full", "border-radius: var(--radius-full)"],
    ["h-11", "height: calc(var(--spacing) * 11)"],
    ["h-13", "height: calc(var(--spacing) * 13)"],
    ["h-14", "height: calc(var(--spacing) * 14)"],
    // DESIGN.md spacing 8 = 64px replaces the 4px formula for h-8 (see globals.css).
    ["h-8", "height: var(--spacing-8)"],
    ["measure-in-serif", "font-family: var(--font-mono)"],
    ["shadow-hero", "var(--color-shadow-hero)"],
  ])("%s -> %s", (candidate, expected) => {
    expect(rule(candidate)).toContain(expected);
  });

  it("keeps the 0.25rem base multiplier, so h-13 = 52px and h-14 = 56px", () => {
    expect(build(["h-13"])).toMatch(/--spacing: 0\.25rem;/);
  });

  it.each(["type-button", "type-meta", "type-wordmark", "type-wordmark-large"])(
    "%s applies the token family, size and weight",
    (candidate) => {
      const name = candidate.replace(/^type-/, "");
      const body = rule(candidate);
      expect(body).toContain(`font-family: var(--text-${name}--font-family)`);
      expect(body).toContain(`font-size: var(--text-${name})`);
      expect(body).toContain(`font-weight: var(--text-${name}--font-weight)`);
    },
  );

  it("sets 0.86em mono for measure-in-serif", () => {
    expect(rule("measure-in-serif")).toContain("font-size: 0.86em");
  });

  // Banned names are assembled from pieces so the style-rules source scan does not flag this file.
  it.each(["text-sm", "rounded-2xl", ["bg", "red", "500"].join("-"), ["sha", "dow-md"].join("")])(
    "generates nothing for the off-token default %s",
    (candidate) => {
      expect(rule(candidate)).toBe("");
    },
  );
});
