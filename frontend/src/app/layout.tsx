import type { Metadata, Viewport } from "next";
import { Figtree, IBM_Plex_Mono, Newsreader } from "next/font/google";
import "./globals.css";

import { cn } from "@/lib/utils";

import { Providers } from "./providers";

// Fonts are downloaded at build/dev time and served from /_next/static/media, so a phone on the
// laptop's Wi-Fi without internet still gets them (UX-DR2, NFR-2). No Google host at runtime.
// Newsreader and Figtree are variable fonts: one file covers 400-600 (Newsreader, plus italic)
// and 400-700 (Figtree). IBM Plex Mono is static, so its weights are listed.
const newsreader = Newsreader({
  subsets: ["latin"],
  weight: "variable",
  style: ["normal", "italic"],
  display: "swap",
  variable: "--font-newsreader",
  fallback: ["Georgia", "serif"],
});

const figtree = Figtree({
  subsets: ["latin"],
  weight: "variable",
  display: "swap",
  variable: "--font-figtree",
  fallback: ["Arial", "sans-serif"],
});

const plexMono = IBM_Plex_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  display: "swap",
  variable: "--font-plex-mono",
  fallback: ["Consolas", "monospace"],
});

export const metadata: Metadata = {
  title: "AIcoach",
  description:
    "A golf coach in the browser that talks in plain language and pins every number it says to measured evidence.",
};

// Light only: tells the browser not to apply its own dark styling (form controls, scrollbars).
export const viewport: Viewport = {
  colorScheme: "light",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={cn(newsreader.variable, figtree.variable, plexMono.variable, "h-full antialiased")}
    >
      <body className="min-h-full flex flex-col">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
