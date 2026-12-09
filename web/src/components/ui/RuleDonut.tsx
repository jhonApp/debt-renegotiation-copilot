import type { RuleOutcome } from "../../api/types";
import { copy } from "../../copy/pt-BR";
import { donutSegments } from "../../lib/visuals";

const R = 40;
const C = 2 * Math.PI * R;
const GAP = 0.012; // fraction of the circle left between segments

/** 104 px donut: one segment per rule. The rule pills below it are the text equivalent. */
export function RuleDonut({ rules, status }: { rules: RuleOutcome[]; status?: string }) {
  const donut = donutSegments(rules, status);
  if (!donut) return null;
  const blocked = donut.segments.filter((s) => s.result === "BLOCK").length;
  const skipped = donut.segments.filter((s) => s.result === "SKIPPED").length;
  return (
    <svg
      className="donut"
      width={104}
      height={104}
      viewBox="0 0 104 104"
      role="img"
      aria-label={copy.readiness.donutLabel(donut.passed, donut.total, blocked, skipped)}
    >
      <g transform="rotate(-90 52 52)">
        {donut.segments.map((s) => (
          <circle
            key={s.ruleId}
            className={`seg seg-${s.result}`}
            cx={52}
            cy={52}
            r={R}
            fill="none"
            strokeWidth={14}
            strokeDasharray={`${Math.max(0, s.length - GAP) * C} ${C}`}
            strokeDashoffset={-s.start * C}
          />
        ))}
      </g>
      <text x={52} y={52} textAnchor="middle" dominantBaseline="central" className="donut-text">
        {donut.passed}/{donut.total}
      </text>
    </svg>
  );
}
