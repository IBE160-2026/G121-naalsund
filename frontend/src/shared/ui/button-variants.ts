import { cva } from "class-variance-authority";

// Usage: one clay primary per screen; later page stories assert it.
// primary = the one main action; secondary = card with an ink border; dark = "New swing" and
// destructive confirmations inside a sheet (DESIGN.md Buttons).
// Kept out of the "use client" button module so Server Components (the landing page) can style a
// Next `Link` with it: a function exported from a client module cannot be called on the server.
export const buttonVariants = cva(
  "inline-flex shrink-0 cursor-pointer items-center justify-center gap-2 rounded-full px-6 whitespace-nowrap select-none type-button transition-colors disabled:cursor-not-allowed",
  {
    variants: {
      variant: {
        primary: "h-14 md:h-13",
        secondary: "h-13 border-[1.4px] border-ink bg-card text-ink",
        dark: "h-11 bg-ink text-ink-on-dark",
      },
      disabled: {
        true: "",
        false: "",
      },
    },
    compoundVariants: [
      { variant: "primary", disabled: false, className: "bg-clay text-on-clay" },
      { variant: "primary", disabled: true, className: "bg-paper-2 text-ink-2" },
    ],
    defaultVariants: { variant: "primary", disabled: false },
  },
);
