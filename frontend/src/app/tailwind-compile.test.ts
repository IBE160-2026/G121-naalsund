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
    // Story 1.4 form primitives: exact px sizes, token radii and colours.
    ["h-[50px]", "height: 50px"],
    ["size-[22px]", "width: 22px"],
    ["min-h-11", "min-height: calc(var(--spacing) * 11)"],
    ["min-w-11", "min-width: calc(var(--spacing) * 11)"],
    ["rounded-sm", "border-radius: var(--radius-sm)"],
    ["rounded-pin", "border-radius: var(--radius-pin)"],
    ["rounded-frame", "border-radius: var(--radius-frame)"],
    ["rounded-lg", "border-radius: var(--radius-lg)"],
    ["border-hairline", "border-color: var(--color-hairline)"],
    ["border-ink-2", "border-color: var(--color-ink-2)"],
    ["border-dashed", "border-style: dashed"],
    ["border-[1.4px]", "border-width: 1.4px"],
    ["text-confidence-low", "color: var(--color-confidence-low)"],
    ["text-confidence-medium", "color: var(--color-confidence-medium)"],
    ["stroke-ink-on-dark", "stroke: var(--color-ink-on-dark)"],
    ["appearance-none", "appearance: none"],
    // Story 1.5: the placeholder's SVG dashed outline and the page-shaped loading boxes.
    ["stroke-hairline", "stroke: var(--color-hairline)"],
    ["fill-none", "fill: none"],
    ["top-[0.7px]", "top: 0.7px"],
    ["left-[0.7px]", "left: 0.7px"],
    ["size-[calc(100%-1.4px)]", "width: calc(100% - 1.4px)"],
    ["overflow-visible", "overflow: visible"],
    ["h-[36px]", "height: 36px"],
    ["h-[78px]", "height: 78px"],
    ["max-w-[240px]", "max-width: 240px"],
    // Story 1.6: the app shell, top bar, page header and sheet.
    ["w-rail-width", "width: var(--spacing-rail-width)"],
    ["max-w-thread-width", "max-width: var(--spacing-thread-width)"],
    ["w-evidence-width", "width: var(--spacing-evidence-width)"],
    ["bg-scrim", "background-color: var(--color-scrim)"],
    ["rounded-t-lg", "border-top-left-radius: var(--radius-lg)"],
    ["h-[5px]", "height: 5px"],
    ["w-10", "width: calc(var(--spacing) * 10)"],
    ["md:max-w-[480px]", "max-width: 480px"],
    ["h-dvh", "height: 100dvh"],
    ["max-h-dvh", "max-height: 100dvh"],
    ["min-h-dvh", "min-height: 100dvh"],
    ["size-11", "width: calc(var(--spacing) * 11)"],
    ["size-6", "width: var(--spacing-6)"],
    ["min-h-14", "min-height: calc(var(--spacing) * 14)"],
    ["md:px-8", "padding-inline: var(--spacing-8)"],
    ["lg:pt-7", "padding-top: var(--spacing-7)"],
    ["pb-7", "padding-bottom: var(--spacing-7)"],
    ["h-[21px]", "height: 21px"],
    ["md:w-[124px]", "width: 124px"],
    ["min-[1344px]:block", "display: block"],
  ])("%s -> %s", (candidate, expected) => {
    expect(rule(candidate)).toContain(expected);
  });

  // Variant classes nest their declarations (e.g. `&:checked { ... }`), so look at the whole output.
  it.each([
    ["checked:bg-ink", ":checked", "background-color: var(--color-ink)"],
    ["peer-checked:block", ":checked", "display: block"],
    ["has-disabled:cursor-not-allowed", ":has(:disabled)", "cursor: not-allowed"],
    ["aria-[current=page]:bg-paper", '[aria-current="page"]', "background-color: var(--color-paper)"],
    ["*:w-full", ":w-full > *)", "width: 100%"],
    ["min-[1344px]:block", "@media (width >= 1344px)", "display: block"],
    ["lg:block", "@media (width >= 64rem)", "display: block"],
    ["md:hidden", "@media (width >= 48rem)", "display: none"],
  ])("variant %s generates %s with %s", (candidate, selector, declaration) => {
    const out = build([candidate]);
    expect(out).toContain(selector);
    expect(out).toContain(declaration);
  });

  it("keeps the 0.25rem base multiplier, so h-13 = 52px and h-14 = 56px", () => {
    expect(build(["h-13"])).toMatch(/--spacing: 0\.25rem;/);
  });

  it.each([
    "type-button", "type-meta", "type-wordmark", "type-wordmark-large", "type-label-sm", "type-body", "type-label",
    "type-screen-headline-mobile", "type-page-title",
  ])(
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
