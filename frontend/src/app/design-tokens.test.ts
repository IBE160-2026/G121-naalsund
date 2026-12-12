// @vitest-environment node
// Token parity: every DESIGN.md frontmatter token lives in the globals.css @theme with the same
// value (UX-DR1, UX-DR2, UX-DR49). DESIGN.md is only read here, never changed.
import fs from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";
import { parse } from "yaml";

const FRONTEND_DIR = path.resolve(__dirname, "../..");
const REPO_DIR = path.resolve(FRONTEND_DIR, "..");
const DESIGN_MD = path.join(
  REPO_DIR,
  "docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/DESIGN.md",
);
const GLOBALS_CSS = path.join(FRONTEND_DIR, "src/app/globals.css");

type TypographyToken = {
  fontFamily: string;
  fontSize: string;
  fontWeight: string;
  lineHeight?: string;
  fontStyle?: string;
};
type DesignTokens = {
  colors: Record<string, string>;
  rounded: Record<string, string>;
  spacing: Record<string, string>;
  typography: Record<string, TypographyToken>;
};

const FAMILY_VAR: Record<string, string> = {
  Newsreader: "var(--font-serif)",
  Figtree: "var(--font-sans)",
  "IBM Plex Mono": "var(--font-mono)",
};

export function readDesignTokens(markdown: string): DesignTokens {
  const match = /^---\r?\n([\s\S]*?)\r?\n---/.exec(markdown);
  if (!match) throw new Error("DESIGN.md has no frontmatter");
  return parse(match[1]) as DesignTokens;
}

/** Custom properties declared inside the `@theme` block(s) of a stylesheet. */
export function readThemeVars(css: string): Map<string, string> {
  const vars = new Map<string, string>();
  const withoutComments = css.replace(/\/\*[\s\S]*?\*\//g, "");
  for (const block of withoutComments.matchAll(/@theme\b[^{]*\{([^}]*)\}/g)) {
    for (const decl of block[1].matchAll(/(--[\w*-]+)\s*:\s*([^;]+);/g)) {
      vars.set(decl[1], decl[2].trim());
    }
  }
  return vars;
}

/** Every expected `@theme` variable for the DESIGN.md tokens, as [name, value, compare]. */
function expectedVars(tokens: DesignTokens): Array<[string, string]> {
  const out: Array<[string, string]> = [];
  for (const [k, v] of Object.entries(tokens.colors)) out.push([`--color-${k}`, v]);
  for (const [k, v] of Object.entries(tokens.rounded)) out.push([`--radius-${k}`, v]);
  for (const [k, v] of Object.entries(tokens.spacing)) out.push([`--spacing-${k}`, v]);
  for (const [k, t] of Object.entries(tokens.typography)) {
    out.push([`--text-${k}`, t.fontSize]);
    out.push([`--text-${k}--font-weight`, String(t.fontWeight)]);
    const family = FAMILY_VAR[t.fontFamily];
    if (!family) throw new Error(`unknown font family ${t.fontFamily} on ${k}`);
    out.push([`--text-${k}--font-family`, family]);
    if (t.lineHeight) out.push([`--text-${k}--line-height`, t.lineHeight]);
    if (t.fontStyle) out.push([`--text-${k}--font-style`, t.fontStyle]);
  }
  return out;
}

export function tokenProblems(tokens: DesignTokens, vars: Map<string, string>): string[] {
  const problems: string[] = [];
  for (const [name, want] of expectedVars(tokens)) {
    const got = vars.get(name);
    if (got === undefined) problems.push(`${name} missing (DESIGN.md: ${want})`);
    else {
      const same = name.startsWith("--color-") ? got.toLowerCase() === want.toLowerCase() : got === want;
      if (!same) problems.push(`${name} is ${got}, DESIGN.md says ${want}`);
    }
  }
  // Reverse direction: no token in @theme that DESIGN.md lacks (the `*: initial` resets excepted).
  const expected = new Set(expectedVars(tokens).map(([name]) => name));
  for (const name of vars.keys()) {
    if (name.endsWith("*")) continue;
    if (/^--(?:color|radius|spacing|text)-/.test(name) && !expected.has(name)) {
      problems.push(`${name} is not a DESIGN.md token`);
    }
  }
  const italic = new Set(
    Object.entries(tokens.typography)
      .filter(([, t]) => t.fontStyle)
      .map(([k]) => `--text-${k}--font-style`),
  );
  for (const name of vars.keys()) {
    if (name.endsWith("--font-style") && !italic.has(name)) problems.push(`${name} is not italic in DESIGN.md`);
  }
  return problems;
}

const tokens = readDesignTokens(fs.readFileSync(DESIGN_MD, "utf8"));
const css = fs.readFileSync(GLOBALS_CSS, "utf8");
const cssNoComments = css.replace(/\/\*[\s\S]*?\*\//g, "");
const vars = readThemeVars(css);

describe("design tokens (DESIGN.md frontmatter = globals.css @theme)", () => {
  it("has every colour, radius, spacing and typography token with the exact value", () => {
    expect(Object.keys(tokens.colors).length).toBeGreaterThan(0);
    expect(Object.keys(tokens.typography).length).toBeGreaterThan(0);
    expect(tokenProblems(tokens, vars)).toEqual([]);
  });

  it("detects drift: a removed or changed token fails", () => {
    const removed = new Map(vars);
    removed.delete("--color-clay");
    expect(tokenProblems(tokens, removed)).toEqual([expect.stringContaining("--color-clay missing")]);
    const changed = new Map(vars);
    changed.set("--text-meta", "13px");
    expect(tokenProblems(tokens, changed)).toEqual([expect.stringContaining("--text-meta is 13px")]);
    const lower = new Map(vars);
    lower.set("--color-clay", tokens.colors.clay.toLowerCase());
    expect(tokenProblems(tokens, lower)).toEqual([]);
    const extra = new Map(vars);
    extra.set("--color-foo", "#000000");
    expect(tokenProblems(tokens, extra)).toEqual(["--color-foo is not a DESIGN.md token"]);
  });

  it("clears the Tailwind default palette before the tokens and keeps no shadcn palette", () => {
    const theme = /@theme\b[^{]*\{([^}]*)\}/.exec(cssNoComments)?.[1] ?? "";
    const firstToken = theme.indexOf("--color-paper:");
    expect(firstToken).toBeGreaterThan(0);
    const resets = [
      "--color-*: initial;",
      "--text-*: initial;",
      "--radius-*: initial;",
      "--shadow-*: initial;",
      "--inset-shadow-*: initial;",
      "--drop-shadow-*: initial;",
      "--text-shadow-*: initial;",
    ];
    for (const reset of resets) {
      const clear = theme.indexOf(reset);
      expect(clear, reset).toBeGreaterThanOrEqual(0);
      expect(clear, `${reset} before the tokens`).toBeLessThan(firstToken);
    }
    expect(vars.get("--radius-full")).toBe("9999px");
    expect(cssNoComments).not.toMatch(
      /--(?:background|foreground|primary|secondary|muted|accent|destructive|popover|input|ring|border|sidebar|chart)[\w-]*\s*:/,
    );
    expect(cssNoComments).not.toMatch(/--color-(?:background|foreground|primary|muted|destructive|sidebar|chart)/);
  });

  it("uses only px sizes of at least 12px for every --text-* size", () => {
    for (const [name, value] of vars) {
      if (!/^--text-[\w-]+$/.test(name) || name.includes("--", 2)) continue;
      const px = /^(\d+(?:\.\d+)?)px$/.exec(value);
      expect(px, `${name}: ${value}`).not.toBeNull();
      expect(Number(px![1]), `${name}: ${value}`).toBeGreaterThanOrEqual(12);
    }
  });

  it("builds the three families from the next/font variables and their fallbacks", () => {
    expect(vars.get("--font-serif")).toBe("var(--font-newsreader), Georgia, serif");
    expect(vars.get("--font-sans")).toBe("var(--font-figtree), Arial, sans-serif");
    expect(vars.get("--font-mono")).toBe("var(--font-plex-mono), Consolas, monospace");
  });

  it("has a type-<name> utility applying every property of each typography token", () => {
    for (const [k, t] of Object.entries(tokens.typography)) {
      const body = new RegExp(`@utility type-${k} \\{([^}]*)\\}`).exec(cssNoComments)?.[1];
      expect(body, `type-${k}`).toBeDefined();
      expect(body).toContain(`font-family: var(--text-${k}--font-family)`);
      expect(body).toContain(`font-size: var(--text-${k})`);
      expect(body).toContain(`font-weight: var(--text-${k}--font-weight)`);
      if (t.lineHeight) expect(body).toContain(`line-height: var(--text-${k}--line-height)`);
      if (t.fontStyle) expect(body).toContain(`font-style: var(--text-${k}--font-style)`);
      else expect(body).not.toContain("font-style");
    }
  });

  it("is light only", () => {
    expect(cssNoComments).not.toMatch(/\.dark\b/);
    expect(cssNoComments).not.toMatch(/(?<![\w-])dark:/);
    expect(cssNoComments).not.toMatch(/@custom-variant\s+dark/);
    expect(cssNoComments).not.toMatch(/prefers-color-scheme:\s*dark/);
    expect(cssNoComments).toMatch(/html\s*\{[^}]*color-scheme:\s*light;/);
  });

  it("puts the body on paper with ink text in the sans family and hairline borders", () => {
    const body = /(?<![\w-])body\s*\{([^}]*)\}/.exec(cssNoComments)?.[1] ?? "";
    expect(body).toContain("background-color: var(--color-paper)");
    expect(body).toContain("color: var(--color-ink)");
    expect(body).toContain("font-family: var(--font-sans)");
    expect(cssNoComments).toMatch(/\*,[^{]*\{\s*border-color: var\(--color-hairline\);/);
  });

  it("has the focus ring and the reduced-motion rules", () => {
    const focus = /:focus-visible\s*\{([^}]*)\}/.exec(cssNoComments)?.[1] ?? "";
    expect(focus).toContain("outline: 2px solid var(--color-evidence-teal)");
    expect(focus).toContain("outline-offset: 2px");
    const reduced = /@media \(prefers-reduced-motion: reduce\) \{([\s\S]*?)\n\}/.exec(cssNoComments)?.[1] ?? "";
    expect(reduced).toMatch(/scroll-behavior: auto/);
    expect(reduced).toMatch(/transition: none/);
    expect(reduced).toMatch(/animation: none/);
  });

  it("sets measured values inside serif text in mono at 0.86em", () => {
    const body = /@utility measure-in-serif \{([^}]*)\}/.exec(cssNoComments)?.[1] ?? "";
    expect(body).toContain("font-family: var(--font-mono)");
    expect(body).toContain("font-size: 0.86em");
  });
});
