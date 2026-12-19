import { pieces } from "@/components/stage/pieces";

const COLORS = { red: "#d3122f", blue: "#4a78ea", silver: "#f1f5fd" };

const path = (rings: [number, number][][]) =>
  rings.map((ring) => `M${ring.map(([x, y]) => `${x} ${-y}`).join("L")}Z`).join("");

/** The star as a flat drawing: in the header, and where 3D is not available. */
export function Mark({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="-1.02 -1.02 2.04 2.04" aria-hidden="true">
      {pieces.map(({ color, rings }, index) => (
        <path key={index} d={path(rings)} fill={COLORS[color]} fillRule="evenodd" />
      ))}
    </svg>
  );
}
