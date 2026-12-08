import { ICONS } from "./icons";

// Not in the Kubai export; drawn to the same 1.5 line weight.
const EXTRA: Record<string, string[]> = {
  "arrow-left": ["M19 12L5 12", "M11 6L5 12L11 18"],
};

/** Kubai Line icon drawn from its path data. No HTML strings. */
export function Icon({ name, size = 20 }: { name: string; size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      {(ICONS[name] ?? EXTRA[name] ?? []).map((d, i) => (
        <path key={i} d={d} />
      ))}
    </svg>
  );
}
