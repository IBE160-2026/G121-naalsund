// Small decorative icons from mockups/01-landing.svg; always hidden from assistive tech.

export function LockIcon() {
  return (
    <svg viewBox="0 0 12 16" width={12} height={14} aria-hidden="true" focusable="false" className="shrink-0">
      <rect x={1} y={7} width={10} height={8} rx={1.5} ry={1.5} strokeWidth={1.3} className="fill-none stroke-ink-2" />
      <path
        d="M3.5 7 L3.5 4.5 Q6 1 8.5 4.5 L8.5 7"
        strokeWidth={1.3}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="fill-none stroke-ink-2"
      />
    </svg>
  );
}

export function EvidencePinIcon() {
  return (
    <svg viewBox="0 0 18 18" width={16} height={16} aria-hidden="true" focusable="false" className="shrink-0">
      <path d="M9 17 L9 11" strokeWidth={1.6} strokeLinecap="round" className="fill-none stroke-evidence-teal" />
      <path
        d="M5 2 L13 2 L12 7 L14.5 11 L3.5 11 L6 7 Z"
        strokeWidth={1.6}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="fill-none stroke-evidence-teal"
      />
    </svg>
  );
}

export function SendIcon() {
  return (
    <svg viewBox="0 0 28 28" width={28} height={28} aria-hidden="true" focusable="false" className="shrink-0">
      <circle cx={14} cy={14} r={14} className="fill-clay" />
      <path
        d="M8 14 L20 14 M15 9 L20 14 L15 19"
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="fill-none stroke-on-clay"
      />
    </svg>
  );
}

export function CrossIcon() {
  return (
    <svg viewBox="0 0 18 18" width={18} height={18} aria-hidden="true" focusable="false" className="shrink-0">
      <path
        d="M4 4 L14 14 M14 4 L4 14"
        strokeWidth={1.5}
        strokeLinecap="round"
        className="fill-none stroke-confidence-low"
      />
    </svg>
  );
}
