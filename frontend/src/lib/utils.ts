import { createCn } from "cn/config";

/**
 * The DESIGN.md typography token names (`text-<name>` sizes and `type-<name>` classes).
 * src/lib/utils.test.ts checks this list against the DESIGN.md frontmatter.
 */
export const TYPOGRAPHY_TOKENS = [
  "display-hero",
  "display-section",
  "wordmark",
  "wordmark-large",
  "page-title",
  "page-title-mobile",
  "screen-headline-mobile",
  "panel-title",
  "coach-lead",
  "coach-lead-mobile",
  "coach-body",
  "coach-name",
  "feel-cue",
  "feel-cue-mobile",
  "quote-mark",
  "quote-mark-mobile",
  "fault-name",
  "exercise-name",
  "card-title-lg",
  "card-title",
  "card-title-sm",
  "step-name",
  "row-title",
  "label",
  "frame-label",
  "label-strong",
  "label-sm",
  "body",
  "body-lg",
  "button",
  "chip",
  "player-message",
  "meta",
  "confidence-word",
  "measure-hero",
  "measure-card",
  "measure-mobile",
  "measure-inline",
  "dose",
  "pin",
  "mono-meta",
] as const;

/**
 * Class merging that knows the AIcoach tokens: `text-<token>` is a font size (not a colour), so
 * `cn("text-label", "text-ink")` keeps both, and the last `type-<token>` wins.
 */
export const cn = createCn<"type-token">({
  extend: {
    classGroups: {
      "font-size": [{ text: [...TYPOGRAPHY_TOKENS] }],
      "type-token": [{ type: [...TYPOGRAPHY_TOKENS] }],
      // DESIGN.md radius names, so the last rounded-<token> wins.
      rounded: [{ rounded: ["bar", "pin", "thumb", "frame", "sm", "md", "lg", "device", "full"] }],
    },
  },
});
