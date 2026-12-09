import type { RuleOutcome } from "../../api/types";
import { copy } from "../../copy/pt-BR";
import { donutArcs, donutSegments } from "../../lib/visuals";

const R = 44; // centre line of a 16 px ring in a 104 px box (outer 52, hole 72)
const C = 2 * Math.PI * R;

/** 104 px donut, ring 16 px, one contiguous arc per rule. The rule rows next to it are the text equivalent. */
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
        {donutArcs(donut.segments).map((s) => (
          <circle
            key={s.ruleId}
            className={`seg seg-${s.result}`}
            cx={52}
            cy={52}
            r={R}
            fill="none"
            strokeWidth={16}
            strokeDasharray={`${s.length * C} ${C}`}
            strokeDashoffset={-s.start * C}
          />
        ))}
      </g>
      <path className="donut-hole" d="M52 16a36 36 0 1 0 0 72a36 36 0 1 0 0-72z" />
      <text x={52} y={52} textAnchor="middle" dominantBaseline="central" className="donut-n">
        {donut.passed}
        <tspan className="donut-total">/{donut.total}</tspan>
      </text>
    </svg>
  );
}
