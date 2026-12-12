// Static key-frame skeletons for the landing (UX-DR44): geometry copied from the `<symbol>` defs
// in mockups/01-landing.svg (r3-01-1-kf-adr / -imp / -adr0), painted only with the key-frame
// token classes. No photos, no graph paper, no axes.
import { cn } from "@/lib/utils";

type Pose = {
  /** [x1, y1, x2, y2, width] translucent capsules: far side (10%) and near side (17%). */
  far: number[][];
  near: number[][];
  head: [number, number];
  club: number[];
  clubHead: number[];
  skeleton: string;
  joints: number[][];
  hip: [number, number];
};

const ADDRESS: Pose = {
  far: [
    [64.4, 135.96, 108.76, 215.38, 21],
    [108.76, 215.38, 86.58, 299.82, 21],
    [86.58, 299.82, 114.49, 311.27, 12],
  ],
  near: [
    [140.25, 72.99, 64.4, 135.96, 42],
    [64.4, 135.96, 100.18, 217.53, 30],
    [100.18, 217.53, 78.71, 301.96, 21],
    [78.71, 301.96, 106.62, 313.41, 12],
    [140.25, 72.99, 137.03, 80.86, 28],
    [137.03, 80.86, 150.27, 125.94, 19],
    [150.27, 125.94, 168.87, 165.29, 16],
  ],
  head: [166.37, 48.3],
  club: [168.87, 165.29, 279.07, 311.98],
  clubHead: [267.07, 312.98, 283.07, 312.98],
  skeleton:
    "M166.37 48.3 L140.25 72.99 M140.25 72.99 L64.4 135.96 M64.4 135.96 L100.18 217.53 M100.18 217.53 L78.71 301.96 M78.71 301.96 L106.62 313.41 M78.71 301.96 L69.41 313.41 M140.25 72.99 L137.03 80.86 M137.03 80.86 L150.27 125.94 M150.27 125.94 L168.87 165.29",
  joints: [
    [166.37, 48.3],
    [140.25, 72.99],
    [137.03, 80.86],
    [150.27, 125.94],
    [168.87, 165.29],
    [100.18, 217.53],
    [78.71, 301.96],
    [106.62, 313.41],
    [69.41, 313.41],
  ],
  hip: [64.4, 135.96],
};

const IMPACT: Pose = {
  far: [
    [89.44, 128.08, 113.77, 210.37, 21],
    [113.77, 210.37, 88.01, 299.82, 21],
    [88.01, 299.82, 115.92, 311.27, 12],
  ],
  near: [
    [148.84, 61.54, 89.44, 128.08, 42],
    [89.44, 128.08, 118.78, 211.8, 30],
    [118.78, 211.8, 83, 296.96, 21],
    [83, 296.96, 108.76, 313.41, 12],
    [148.84, 61.54, 145.26, 68.69, 28],
    [145.26, 68.69, 159.57, 115.92, 19],
    [159.57, 115.92, 174.6, 161.72, 16],
  ],
  head: [172.45, 38.64],
  club: [174.6, 161.72, 279.78, 311.98],
  clubHead: [267.78, 312.98, 283.78, 312.98],
  skeleton:
    "M172.45 38.64 L148.84 61.54 M148.84 61.54 L89.44 128.08 M89.44 128.08 L118.78 211.8 M118.78 211.8 L83 296.96 M83 296.96 L108.76 313.41 M83 296.96 L78.71 302.68 M148.84 61.54 L145.26 68.69 M145.26 68.69 L159.57 115.92 M159.57 115.92 L174.6 161.72",
  joints: [
    [172.45, 38.64],
    [148.84, 61.54],
    [145.26, 68.69],
    [159.57, 115.92],
    [174.6, 161.72],
    [118.78, 211.8],
    [83, 296.96],
    [108.76, 313.41],
    [78.71, 302.68],
  ],
  hip: [89.44, 128.08],
};

/**
 * - `address` / `impact`: the cited frames (hip ringed, dashed address line through the address
 *   hip; impact adds the dashed address pose and the dimension arrow to the impact hip).
 * - `address-plain`: the bare address pose (clip thumbnail).
 * - `posture` / `over-the-top`: the address pose with that fault's reference and measured lines.
 */
export type KeyFrameVariant = "address" | "impact" | "address-plain" | "posture" | "over-the-top";

type KeyFrameProps = {
  variant: KeyFrameVariant;
  /** Text label (role="img"); without one the frame is decorative and hidden. */
  label?: string;
  className?: string;
};

function Capsules({ lines, opacity }: { lines: number[][]; opacity: string }) {
  return lines.map(([x1, y1, x2, y2, w]) => (
    <line
      key={`${x1}-${y1}-${x2}-${y2}`}
      x1={x1}
      y1={y1}
      x2={x2}
      y2={y2}
      strokeWidth={w}
      strokeLinecap="round"
      className={cn("stroke-ghost-body", opacity)}
    />
  ));
}

function Figure({ pose, ringHip }: { pose: Pose; ringHip: boolean }) {
  const [hx, hy] = pose.hip;
  const [c1, c2, c3, c4] = pose.club;
  const [h1, h2, h3, h4] = pose.clubHead;
  return (
    <>
      <Capsules lines={pose.far} opacity="opacity-10" />
      <Capsules lines={pose.near} opacity="opacity-[0.17]" />
      <circle cx={pose.head[0]} cy={pose.head[1]} r={20} className="fill-ghost-body opacity-[0.17]" />
      <line x1={c1} y1={c2} x2={c3} y2={c4} strokeWidth={3.4} strokeLinecap="round" className="stroke-club" />
      <line x1={h1} y1={h2} x2={h3} y2={h4} strokeWidth={6} strokeLinecap="round" className="stroke-club" />
      <circle cx={294} cy={308} r={6} className="fill-ball" />
      <path
        d={pose.skeleton}
        strokeWidth={3.4}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="fill-none stroke-body-line"
      />
      {pose.joints.map(([x, y]) => (
        <circle
          key={`${x}-${y}`}
          cx={x}
          cy={y}
          r={5.6}
          strokeWidth={2.6}
          className="fill-keyframe-ground stroke-body-line"
        />
      ))}
      {ringHip ? (
        <>
          <circle cx={hx} cy={hy} r={13} strokeWidth={2} className="fill-none stroke-body-line opacity-80" />
          <circle cx={hx} cy={hy} r={6.5} className="fill-body-line" />
        </>
      ) : (
        <circle cx={hx} cy={hy} r={5.6} strokeWidth={2.6} className="fill-keyframe-ground stroke-body-line" />
      )}
    </>
  );
}

/** Dashed paper reference line through the address hip (9 7 at 75%). */
function AddressLine() {
  return (
    <line
      x1={64.4}
      y1={-10}
      x2={64.4}
      y2={316}
      strokeWidth={2.4}
      strokeDasharray="9 7"
      className="stroke-paper opacity-75"
    />
  );
}

function ImpactExtras() {
  return (
    <>
      {/* The "+7%" dimension arrow from the address hip line to the impact hip. */}
      <line x1={64.4} y1={94.08} x2={89.44} y2={94.08} strokeWidth={3} className="stroke-body-line" />
      <path
        d="M80.44 86.08 L89.44 94.08 L80.44 102.08"
        strokeWidth={3}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="fill-none stroke-body-line"
      />
      <line x1={64.4} y1={82.08} x2={64.4} y2={106.08} strokeWidth={3} className="stroke-body-line" />
    </>
  );
}

/** Address pose drawn dashed under the impact pose (7 6 at 40%). */
function AddressGhost() {
  return (
    <path
      d={ADDRESS.skeleton}
      strokeWidth={2.4}
      strokeDasharray="7 6"
      className="fill-none stroke-body-line opacity-40"
    />
  );
}

function PostureLines() {
  return (
    <>
      <line x1={64.4} y1={135.96} x2={155.34} y2={57.9} strokeWidth={4} strokeDasharray="10 7.5" className="stroke-paper" />
      <line x1={64.4} y1={135.96} x2={170.13} y2={102.07} strokeWidth={5} className="stroke-body-line" />
    </>
  );
}

function OverTheTopLines() {
  return (
    <>
      <path
        d="M168.87 165.29 Q102.91 108.62 118 8"
        strokeWidth={4}
        strokeDasharray="10 7.5"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="fill-none stroke-paper"
      />
      <path
        d="M118 8 Q225 40 183.96 150.2"
        strokeWidth={5}
        strokeLinecap="round"
        strokeLinejoin="round"
        className="fill-none stroke-body-line"
      />
    </>
  );
}

/** A 322:360 key frame on key-frame ground with the floor band (DESIGN.md Key frame). */
export function KeyFrame({ variant, label, className }: KeyFrameProps) {
  const pose = variant === "impact" ? IMPACT : ADDRESS;
  const cited = variant === "address" || variant === "impact";
  return (
    <svg
      viewBox="0 -30 322 360"
      role={label ? "img" : undefined}
      aria-label={label}
      aria-hidden={label ? undefined : true}
      focusable="false"
      data-slot="key-frame"
      data-variant={variant}
      className={cn("block h-auto w-full", className)}
    >
      <rect x={0} y={-30} width={322} height={360} className="fill-keyframe-ground" />
      <rect x={0} y={316} width={322} height={14} className="fill-keyframe-floor" />
      <line x1={0} y1={316} x2={322} y2={316} strokeWidth={2} className="stroke-keyframe-floor-line" />
      {cited ? <AddressLine /> : null}
      {variant === "impact" ? <AddressGhost /> : null}
      <Figure pose={pose} ringHip={cited} />
      {variant === "impact" ? <ImpactExtras /> : null}
      {variant === "posture" ? <PostureLines /> : null}
      {variant === "over-the-top" ? <OverTheTopLines /> : null}
    </svg>
  );
}
