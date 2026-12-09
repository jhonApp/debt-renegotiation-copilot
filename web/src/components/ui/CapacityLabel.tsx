import { copy } from "../../copy/pt-BR";
import { formatCentsParts } from "../../lib/money";
import { capacityMark } from "../../lib/visuals";

/**
 * "capacidade R$ 1.200,00" centred under the capacity mark. `R$` and the number sit in separate spans, and the
 * label is drawn only together with the bar (same `scale`): no scale, no label.
 */
export function CapacityLabel({ capacityCents, scale }: { capacityCents: number; scale: number | null }) {
  if (scale === null) return null;
  const parts = formatCentsParts(capacityCents);
  return (
    <div className="capacity-row" aria-hidden="true">
      <span className="capacity-label" style={{ left: `${capacityMark(capacityCents, scale)}%` }}>
        {copy.scenarios.capacity}{" "}
        <span>{parts.symbol}</span> <span>{parts.number}</span>
      </span>
    </div>
  );
}
