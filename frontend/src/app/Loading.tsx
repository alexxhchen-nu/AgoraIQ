import { DotMatrix } from "dot-anime-react";

// 5x5 ripple from the centre. Index = row * 5 + column.
const RIPPLE = [
  [12],
  [7, 11, 13, 17],
  [2, 6, 8, 10, 14, 16, 18, 22],
  [1, 3, 5, 9, 15, 19, 21, 23],
  [7, 11, 13, 17],
];
const STILL = [[2, 6, 8, 10, 14, 16, 18, 22]];

/** Dots and one plain sentence. Still when the user prefers less motion. */
export function Loading({
  label,
  inline = false,
}: {
  label: string;
  inline?: boolean;
}) {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  return (
    <div className={inline ? "loading inline" : "loading"} role="status">
      <DotMatrix
        sequence={still ? STILL : RIPPLE}
        cols={5}
        rows={5}
        dotSize={inline ? 4 : 5}
        gap={inline ? 2 : 3}
        shape="circle"
        interval={140}
        active={!still}
        color="var(--ag-text)"
        inactiveColor="color-mix(in srgb, var(--ag-text) 18%, transparent)"
        aria-hidden="true"
      />
      <span>{label}</span>
    </div>
  );
}
