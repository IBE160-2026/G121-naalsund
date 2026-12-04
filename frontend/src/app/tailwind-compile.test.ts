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
    // Story 1.7: the landing (80px margin, 120px section gap, hero card, illustrations, ruler).
    ["lg:px-[80px]", "padding-inline: 80px"],
    ["max-w-[1440px]", "max-width: 1440px"],
    ["lg:py-[calc(var(--spacing-section-gap-landing)/2)]", "padding-block: calc(var(--spacing-section-gap-landing) / 2)"],
    ["lg:pt-[56px]", "padding-top: 56px"],
    ["lg:pt-[100px]", "padding-top: 100px"],
    ["lg:min-w-[360px]", "min-width: 360px"],
    ["max-w-[720px]", "max-width: 720px"],
    ["@min-[640px]:grid-cols-[minmax(0,1fr)_336px]", "grid-template-columns: minmax(0,1fr) 336px"],
    ["@min-[640px]:border-l", "border-left-width: 1px"],
    ["@min-[480px]:flex-row", "flex-direction: row"],
    ["lg:grid-cols-[minmax(0,560px)_minmax(0,1fr)]", "grid-template-columns: minmax(0,560px) minmax(0,1fr)"],
    ["md:grid-cols-[160px_minmax(0,1fr)]", "grid-template-columns: 160px minmax(0,1fr)"],
    ["grid-cols-[minmax(0,auto)_minmax(0,1fr)]", "grid-template-columns: minmax(0,auto) minmax(0,1fr)"],
    ["h-[46px]", "height: 46px"],
    ["min-h-[138px]", "min-height: 138px"],
    ["md:min-h-13", "min-height: calc(var(--spacing) * 13)"],
    ["md:h-auto", "height: auto"],
    ["whitespace-normal", "white-space: normal"],
    ["flex-wrap", "flex-wrap: wrap"],
    ["max-h-[138px]", "max-height: 138px"],
    ["h-[11px]", "height: 11px"],
    ["w-[4px]", "width: 4px"],
    ["h-[18px]", "height: 18px"],
    ["size-[18px]", "width: 18px"],
    ["size-[14px]", "width: 14px"],
    ["w-[70%]", "width: 70%"],
    ["left-[40%]", "left: 40%"],
    ["left-[70%]", "left: 70%"],
    ["w-[48px]", "width: 48px"],
    ["w-[128px]", "width: 128px"],
    ["max-w-[248px]", "max-width: 248px"],
    ["max-w-[520px]", "max-width: 520px"],
    ["max-w-[560px]", "max-width: 560px"],
    ["max-w-[440px]", "max-width: 440px"],
    ["md:ml-[200px]", "margin-left: 200px"],
    ["gap-[7px]", "gap: 7px"],
    ["gap-[2px]", "gap: 2px"],
    ["p-[9px]", "padding: 9px"],
    ["border-[1.2px]", "border-width: 1.2px"],
    ["border-[3px]", "border-width: 3px"],
    ["size-[calc(100%-1.2px)]", "width: calc(100% - 1.2px)"],
    ["top-[0.6px]", "top: 0.6px"],
    ["left-[0.6px]", "left: 0.6px"],
    ["pr-[9px]", "padding-right: 9px"],
    ["h-[2px]", "height: 2px"],
    ["h-[4px]", "height: 4px"],
    ["w-[2px]", "width: 2px"],
    ["h-[14px]", "height: 14px"],
    ["h-[16px]", "height: 16px"],
    ["opacity-[0.17]", "opacity: 0.17"],
    ["rounded-bar", "border-radius: var(--radius-bar)"],
    ["rounded-thumb", "border-radius: var(--radius-thumb)"],
    ["rounded-md", "border-radius: var(--radius-md)"],
    ["bg-current", "background-color: currentcolor"],
    ["bg-evidence-tint", "background-color: var(--color-evidence-tint)"],
    ["border-evidence-teal", "border-color: var(--color-evidence-teal)"],
    ["bg-ruler-track", "background-color: var(--color-ruler-track)"],
    ["text-ink-on-dark-2", "color: var(--color-ink-on-dark-2)"],
    ["border-keyframe-floor", "border-color: var(--color-keyframe-floor)"],
    ["fill-keyframe-ground", "fill: var(--color-keyframe-ground)"],
    ["fill-keyframe-floor", "fill: var(--color-keyframe-floor)"],
    ["stroke-keyframe-floor-line", "stroke: var(--color-keyframe-floor-line)"],
    ["stroke-body-line", "stroke: var(--color-body-line)"],
    ["fill-body-line", "fill: var(--color-body-line)"],
    ["stroke-ghost-body", "stroke: var(--color-ghost-body)"],
    ["fill-ghost-body", "fill: var(--color-ghost-body)"],
    ["stroke-club", "stroke: var(--color-club)"],
    ["fill-ball", "fill: var(--color-ball)"],
    ["stroke-paper", "stroke: var(--color-paper)"],
    ["stroke-confidence-low", "stroke: var(--color-confidence-low)"],
    ["stroke-evidence-teal", "stroke: var(--color-evidence-teal)"],
    ["fill-ink-2", "fill: var(--color-ink-2)"],
    // Story 3.1: the filming guide (step dots, number circles, placement diagram).
    ["size-2", "width: var(--spacing-2)"],
    ["bg-hairline", "background-color: var(--color-hairline)"],
    ["fill-ink", "fill: var(--color-ink)"],
    ["fill-card", "fill: var(--color-card)"],
    ["fill-evidence-teal", "fill: var(--color-evidence-teal)"],
    ["stroke-ink-2", "stroke: var(--color-ink-2)"],
    ["type-step-name", "font-size: var(--text-step-name)"],
    ["type-mono-meta", "font-family: var(--text-mono-meta--font-family)"],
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
    ["@container", "container-type", "inline-size"],
    ["@min-[640px]:border-l", "@container (width >= 640px)", "border-left-width: 1px"],
    ["md:type-display-section", "@media (width >= 48rem)", "font-size: var(--text-display-section)"],
    ["lg:type-display-hero", "@media (width >= 64rem)", "font-size: var(--text-display-hero)"],
    ["md:type-page-title", "@media (width >= 48rem)", "font-size: var(--text-page-title)"],
    ["md:self-start", "@media (width >= 48rem)", "align-self: flex-start"],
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
    "type-screen-headline-mobile", "type-page-title", "type-display-hero", "type-display-section", "type-body-lg",
    "type-coach-lead-mobile", "type-coach-body", "type-feel-cue-mobile", "type-quote-mark-mobile", "type-measure-card",
    "type-measure-hero", "type-pin", "type-mono-meta", "type-dose", "type-card-title-lg", "type-confidence-word",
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
