"use client";

import { Fragment } from "react";

import { cn } from "@/lib/utils";
import type { BasedOnItem } from "@/shared/api";
import { InlineCitation, pinNumber } from "@/shared/evidence";

import { CHAT_COPY as COPY } from "./copy";

/**
 * The "Based on:" footnote under a coach message (Story 6.6), in mono teal: each item the server
 * resolved, joined by " · ". An evidence item is its `[n]` citation (a button to the item, plain
 * `[n]` text without a target) and its label; a fact item is its label. Labels come only from the
 * server; nothing is derived here.
 */
export function BasedOn({ items, className }: { items: readonly BasedOnItem[]; className?: string }) {
  return (
    <p data-slot="based-on" className={cn("type-pin text-evidence-teal", className)}>
      {COPY.basedOn}{" "}
      {items.map((item, i) => (
        <Fragment key={`${item.type}-${item.id ?? item.key ?? ""}-${i}`}>
          {i > 0 ? " · " : null}
          <BasedOnEntry item={item} />
        </Fragment>
      ))}
    </p>
  );
}

function BasedOnEntry({ item }: { item: BasedOnItem }) {
  const n = item.type === "evidence" && item.id !== null ? pinNumber(item.id) : null;
  if (item.id === null || n === null) return <>{item.label}</>;
  return (
    <>
      <InlineCitation evidenceKey={item.id} raw={`[${n}]`} raised={false} /> {item.label}
    </>
  );
}
