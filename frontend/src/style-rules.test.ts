// @vitest-environment node
// Source scans for the visual and product rules a reviewer would otherwise have to catch by eye
// (UX-DR1, UX-DR3, UX-DR50, AR-28). Each rule also proves it fires on a bad snippet.
import fs from "node:fs";
import path from "node:path";

import ts from "typescript";
import { describe, expect, it } from "vitest";

const FRONTEND_DIR = path.resolve(__dirname, "..");
const SRC_DIR = path.join(FRONTEND_DIR, "src");
const SCANNED = /\.(?:ts|tsx|css|js|jsx|mjs)$/;

type Violation = { rule: string; file: string; line: number; text: string };

// A utility class starts at the start of a string, after whitespace, a quote, a variant colon,
// "!" or "(", so CSS variables like --color-shadow-hero and identifiers do not match.
const B = String.raw`(?<=^|[\s"'\`:!(])`;
const E = String.raw`(?=$|[\s"'\`);,])`;
const PREFIX = "(?:bg|text|border(?:-[trblxyse])?|ring|ring-offset|outline|fill|stroke|from|via|to|divide|placeholder|caret|accent|decoration|shadow|inset-shadow|drop-shadow)";
const SHADCN = "(?:background|foreground|primary|secondary|muted|accent|destructive|popover|input|ring|border|sidebar|chart)";
const TW_PALETTE = "(?:slate|gray|zinc|neutral|stone|red|orange|amber|yellow|lime|green|emerald|teal|cyan|sky|blue|indigo|violet|purple|fuchsia|pink|rose|black|white)";

/** Rules on class-like strings (string literals and template text in TS, raw text in CSS). */
const CLASS_RULES: Array<[string, RegExp]> = [
  ["shadcn palette class", new RegExp(`${B}${PREFIX}-${SHADCN}(?:-[\\w-]+)?(?:/\\d+)?${E}`)],
  ["Tailwind default colour class", new RegExp(`${B}${PREFIX}-${TW_PALETTE}(?:-\\d{2,3})?(?:/\\d+)?${E}`)],
  ["shadow other than shadow-hero", new RegExp(`${B}(?:drop-|inset-|text-)?shadow(?!-hero${E})(?:-[\\w/.\\[\\]()#-]+)?${E}`)],
  ["gradient utility", new RegExp(`${B}bg-(?:gradient-|linear-|radial|conic)[\\w/\\[\\]()-]*${E}`)],
  // Light only: Tailwind's built-in dark: variant (prefers-color-scheme) must never be used.
  ["dark: variant", new RegExp(`${B}(?:[\\w-]+:)*dark:`)],
  ["red fill", new RegExp(`${B}(?:(?:bg|fill)-(?:red|rose)-[\\w/-]+|bg-destructive[\\w/-]*)${E}`)],
];

/** Rules on the raw source text. */
const RAW_RULES: Array<[string, RegExp, RegExp]> = [
  // [rule, file filter, pattern]
  ["raw colour in .tsx", /\.tsx$/, /#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})\b|\b(?:rgba?|hsla?|oklch)\(/i],
  ["autoplay", /./, /\bautoplay\b/i],
  ["CSS shadow or gradient", /\.css$/, /\b(?:box-shadow|text-shadow)\s*:|\b(?:linear|radial|conic)-gradient\(|\bboxShadow\b/],
];

const SAVE_WORD = /\bsaved?\b/i;

function lineOf(text: string, index: number): number {
  return text.slice(0, index).split("\n").length;
}

/** String literal, template text and JSX text pieces of a TS/TSX source, with their offsets. */
function textPieces(file: string, source: string): Array<{ text: string; pos: number; jsx: boolean }> {
  const kind = file.endsWith("x") ? ts.ScriptKind.TSX : ts.ScriptKind.TS;
  const sf = ts.createSourceFile(file, source, ts.ScriptTarget.Latest, true, kind);
  const out: Array<{ text: string; pos: number; jsx: boolean }> = [];
  const visit = (node: ts.Node) => {
    if (
      ts.isStringLiteral(node) ||
      ts.isNoSubstitutionTemplateLiteral(node) ||
      ts.isTemplateHead(node) ||
      ts.isTemplateMiddle(node) ||
      ts.isTemplateTail(node)
    ) {
      out.push({ text: node.text, pos: node.getStart(sf), jsx: false });
    } else if (ts.isJsxText(node)) {
      out.push({ text: node.text, pos: node.getStart(sf), jsx: true });
    }
    ts.forEachChild(node, visit);
  };
  visit(sf);
  return out;
}

export function scanSource(file: string, source: string): Violation[] {
  const found: Violation[] = [];
  const add = (rule: string, index: number, text: string) =>
    found.push({ rule, file, line: lineOf(source, index), text: text.trim().slice(0, 80) });

  // CSS comments are blanked (line breaks kept), so a comment never counts as a violation.
  const isCss = file.endsWith(".css");
  const css = isCss ? source.replace(/\/\*[\s\S]*?\*\//g, (c) => c.replace(/[^\n]/g, " ")) : "";

  for (const [rule, filter, pattern] of RAW_RULES) {
    if (!filter.test(file)) continue;
    (isCss ? css : source).split("\n").forEach((line, i) => {
      if (pattern.test(line)) found.push({ rule, file, line: i + 1, text: line.trim().slice(0, 80) });
    });
  }

  if (isCss) {
    for (const [rule, pattern] of CLASS_RULES) {
      const g = new RegExp(pattern.source, "gm");
      for (const m of css.matchAll(g)) add(rule, m.index ?? 0, m[0]);
    }
    return found;
  }

  for (const piece of textPieces(file, source)) {
    if (!piece.jsx) {
      for (const [rule, pattern] of CLASS_RULES) {
        if (pattern.test(piece.text)) add(rule, piece.pos, piece.text);
      }
    }
    if (SAVE_WORD.test(piece.text)) add('"Save"/"Saved" copy', piece.pos, piece.text);
  }
  return found;
}

const CAROUSEL = /carousel|swiper|slick|embla|keen-slider|flickity|glide/i;

export function carouselPackages(pkg: { dependencies?: object; devDependencies?: object }): string[] {
  return [...Object.keys(pkg.dependencies ?? {}), ...Object.keys(pkg.devDependencies ?? {})].filter((n) =>
    CAROUSEL.test(n),
  );
}

function walk(dir: string): string[] {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = path.join(dir, e.name);
    return e.isDirectory() ? walk(p) : [p];
  });
}

describe("style rules in src/", () => {
  it("finds no banned colour, depth, autoplay or save patterns", () => {
    const self = path.resolve(__filename);
    const files = walk(SRC_DIR).filter((f) => SCANNED.test(f) && path.resolve(f) !== self);
    expect(files.length).toBeGreaterThan(5);
    const violations = files.flatMap((f) =>
      scanSource(path.relative(FRONTEND_DIR, f).replaceAll("\\", "/"), fs.readFileSync(f, "utf8")),
    );
    expect(violations.map((v) => `${v.file}:${v.line} ${v.rule}: ${v.text}`)).toEqual([]);
  });

  it("has no carousel package in package.json", () => {
    const pkg = JSON.parse(fs.readFileSync(path.join(FRONTEND_DIR, "package.json"), "utf8"));
    expect(carouselPackages(pkg)).toEqual([]);
  });
});

const rulesOf = (file: string, source: string) => scanSource(file, source).map((v) => v.rule);

describe("style rule fixtures", () => {
  it.each([
    ['<svg fill="#A4462A" />', "raw colour in .tsx"],
    ['<div style={{ color: "rgb(1, 2, 3)" }} />', "raw colour in .tsx"],
    ['<div style={{ color: "rgba(1, 2, 3, 0.5)" }} />', "raw colour in .tsx"],
    ['<div style={{ color: "hsl(20 50% 40%)" }} />', "raw colour in .tsx"],
    ['<div style={{ color: "hsla(20, 50%, 40%, 0.5)" }} />', "raw colour in .tsx"],
    ['<div style={{ color: "oklch(0.5 0.1 30)" }} />', "raw colour in .tsx"],
    ['<p className="dark:bg-ink" />', "dark: variant"],
    ['<p className="p-2 md:dark:text-ink" />', "dark: variant"],
    ['<p className="bg-primary" />', "shadcn palette class"],
    ['<p className="p-2 text-muted-foreground" />', "shadcn palette class"],
    ['<p className="bg-background" />', "shadcn palette class"],
    ['<p className="border-input" />', "shadcn palette class"],
    ['<p className="hover:bg-red-500" />', "Tailwind default colour class"],
    ['<p className="text-neutral-600" />', "Tailwind default colour class"],
    ['<p className="shadow-md" />', "shadow other than shadow-hero"],
    ['<p className="rounded shadow" />', "shadow other than shadow-hero"],
    ['<p className="bg-gradient-to-r" />', "gradient utility"],
    ['<p className="bg-linear-to-r" />', "gradient utility"],
    ['<p className="bg-red-50" />', "red fill"],
    ["<video autoPlay />", "autoplay"],
    ['const a = "autoplay";', "autoplay"],
    ['<button>Save</button>', '"Save"/"Saved" copy'],
    ["<p>Saved</p>", '"Save"/"Saved" copy'],
    ['<p aria-label="Save clip" />', '"Save"/"Saved" copy'],
    ["const t = `Saved ${n}`;", '"Save"/"Saved" copy'],
  ])("fires on %s", (snippet, rule) => {
    expect(rulesOf("src/x.tsx", snippet)).toContain(rule);
  });

  it.each([
    '<p className="bg-card text-ink border-hairline" />',
    '<p className="shadow-hero md:shadow-hero" />',
    '<p className="fill-clay stroke-on-clay text-ink-on-dark bg-paper-2" />',
    "function onSave() { saveClip(); }",
    '<p className="type-meta text-ink-2">In your swing library</p>',
    '<a href="#main">Skip</a>',
  ])("passes %s", (snippet) => {
    expect(rulesOf("src/x.tsx", snippet)).toEqual([]);
  });

  it("checks CSS: shadows, gradients and palette classes fire; token variables pass", () => {
    expect(rulesOf("src/a.css", ".x { box-shadow: 0 1px red; }")).toContain("CSS shadow or gradient");
    expect(rulesOf("src/a.css", ".x { background: linear-gradient(red, blue); }")).toContain(
      "CSS shadow or gradient",
    );
    expect(rulesOf("src/a.css", ".x { @apply bg-primary; }")).toContain("shadcn palette class");
    expect(rulesOf("src/a.css", "@theme { --color-shadow-hero: #25201b0f; --shadow-hero: 0 8px 0 0 var(--color-shadow-hero); }")).toEqual([]);
    expect(rulesOf("src/a.css", "/* no shadow here */ .x { color: var(--color-ink); }")).toEqual([]);
    expect(
      rulesOf("src/a.css", "/* never box-shadow: or linear-gradient( here */\n.x { color: var(--color-ink); }"),
    ).toEqual([]);
  });

  it("checks package.json for carousel packages", () => {
    expect(carouselPackages({ dependencies: { "embla-carousel-react": "1" } })).toEqual(["embla-carousel-react"]);
    expect(carouselPackages({ devDependencies: { swiper: "1" } })).toEqual(["swiper"]);
    expect(carouselPackages({ dependencies: { next: "16" } })).toEqual([]);
  });
});
