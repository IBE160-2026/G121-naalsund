// @vitest-environment node
// Fonts are self-hosted through next/font/google (downloaded at build time); no Google host is
// referenced anywhere in the source (UX-DR2, NFR-2, NFR-6).
import fs from "node:fs";
import path from "node:path";

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import RootLayout, { viewport } from "./layout";

vi.mock("next/font/google", () => ({
  Newsreader: () => ({ variable: "nr-var", className: "nr-class", style: {} }),
  Figtree: () => ({ variable: "ft-var", className: "ft-class", style: {} }),
  IBM_Plex_Mono: () => ({ variable: "pm-var", className: "pm-class", style: {} }),
}));
// Providers (inside the layout) registers the signed-out redirect with the router.
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace: () => {} }), usePathname: () => "/" }));

const FRONTEND_DIR = path.resolve(__dirname, "../..");
const SRC_DIR = path.join(FRONTEND_DIR, "src");
const layout = fs.readFileSync(path.join(SRC_DIR, "app/layout.tsx"), "utf8");

/** The options object literal of a `Name({...})` font call in layout.tsx. */
function fontCall(name: string): string {
  const match = new RegExp(`=\\s*${name}\\(\\{([\\s\\S]*?)\\}\\);`).exec(layout);
  expect(match, `${name}(...) call`).not.toBeNull();
  return match![1];
}

function walk(dir: string): string[] {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
    const p = path.join(dir, e.name);
    return e.isDirectory() ? walk(p) : [p];
  });
}

describe("self-hosted fonts", () => {
  it("imports the three families from next/font/google", () => {
    expect(layout).toMatch(
      /import \{ Figtree, IBM_Plex_Mono, Newsreader \} from "next\/font\/google";/,
    );
    expect(layout).not.toMatch(/next\/font\/local/);
  });

  it("loads Newsreader (variable, normal + italic) with Georgia fallback", () => {
    const opts = fontCall("Newsreader");
    expect(opts).toMatch(/subsets: \["latin"\]/);
    expect(opts).toMatch(/weight: "variable"/);
    expect(opts).toMatch(/style: \["normal", "italic"\]/);
    expect(opts).toMatch(/display: "swap"/);
    expect(opts).toMatch(/variable: "--font-newsreader"/);
    expect(opts).toMatch(/fallback: \["Georgia", "serif"\]/);
  });

  it("loads Figtree (variable 400-700) with Arial fallback", () => {
    const opts = fontCall("Figtree");
    expect(opts).toMatch(/subsets: \["latin"\]/);
    expect(opts).toMatch(/weight: "variable"/);
    expect(opts).toMatch(/display: "swap"/);
    expect(opts).toMatch(/variable: "--font-figtree"/);
    expect(opts).toMatch(/fallback: \["Arial", "sans-serif"\]/);
  });

  it("loads IBM Plex Mono 400/500/600 with Consolas fallback", () => {
    const opts = fontCall("IBM_Plex_Mono");
    expect(opts).toMatch(/subsets: \["latin"\]/);
    expect(opts).toMatch(/weight: \["400", "500", "600"\]/);
    expect(opts).toMatch(/display: "swap"/);
    expect(opts).toMatch(/variable: "--font-plex-mono"/);
    expect(opts).toMatch(/fallback: \["Consolas", "monospace"\]/);
  });

  it("puts the font variables on <html lang=\"en\">", () => {
    expect(layout).toMatch(/<html\s+lang="en"/);
    expect(layout).toMatch(/newsreader\.variable, figtree\.variable, plexMono\.variable/);
  });

  it("renders the three font variables on the <html lang=\"en\"> element", () => {
    // RootLayout is a plain synchronous component, so calling it gives the element tree to render.
    const html = renderToStaticMarkup(
      RootLayout({ params: Promise.resolve({}), children: createElement("p", null, "x") }),
    );
    const tag = /<html\b[^>]*>/.exec(html)?.[0] ?? "";
    expect(tag).toMatch(/\blang="en"/);
    const classes = (/class="([^"]*)"/.exec(tag)?.[1] ?? "").split(" ");
    expect(classes).toEqual(expect.arrayContaining(["nr-var", "ft-var", "pm-var"]));
    expect(/<body\b[^>]*>/.exec(html)?.[0]).not.toMatch(/nr-var|ft-var|pm-var/);
  });

  it("declares a light colour scheme in the viewport", () => {
    expect(viewport).toEqual({ colorScheme: "light" });
  });

  it("references no Google font host anywhere in src/ or next.config.ts", () => {
    const self = path.resolve(__filename);
    const files = [...walk(SRC_DIR).filter((f) => path.resolve(f) !== self), path.join(FRONTEND_DIR, "next.config.ts")];
    const hits = files.filter((f) => /fonts\.(googleapis|gstatic)\.com/.test(fs.readFileSync(f, "utf8")));
    expect(hits).toEqual([]);
  });
});
