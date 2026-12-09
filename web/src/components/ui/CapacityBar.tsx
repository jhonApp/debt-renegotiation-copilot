import { capacityFill, capacityMark } from "../../lib/visuals";

/**
 * Installment against the monthly capacity on a scale shared by all scenarios. Pure geometry: it shows no
 * number, and the "cabe / não cabe" label next to it comes from `fits_capacity`, not from this bar.
 * Not drawn when `scale` is null (no usable capacity).
 */
export function CapacityBar({
  installmentCents,
  capacityCents,
  scale,
}: {
  installmentCents: number;
  capacityCents: number;
  scale: number | null;
}) {
  if (scale === null) return null;
  return (
    <div className="capbar" aria-hidden="true" data-testid="capacity-bar">
      <div className="capbar-fill" style={{ width: `${capacityFill(installmentCents, scale)}%` }} />
      <div className="capbar-mark" style={{ left: `${capacityMark(capacityCents, scale)}%` }} />
    </div>
  );
}
