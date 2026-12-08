import type { Blocker } from "../api/types";
import { copy } from "../copy/pt-BR";
import { fieldLabel } from "../lib/fields";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";

const GROUPS: { resolution: Blocker["resolution"]; label: string }[] = [
  { resolution: "ASK_CUSTOMER", label: copy.readiness.askCustomer },
  { resolution: "REFRESH_SYSTEM", label: copy.readiness.refreshSystem },
  { resolution: "HUMAN_REVIEW", label: copy.readiness.humanReview },
];

function mergedBlockers(readiness: Blocker[], pending: Blocker[]): Blocker[] {
  const seen = new Set(readiness.map((b) => `${b.rule_id}|${b.field}`));
  return [...readiness, ...pending.filter((b) => !seen.has(`${b.rule_id}|${b.field}`))];
}

export function ReadinessPanel() {
  const { state } = useSession();
  const run = latestRun(state);
  const decision = run?.decision;
  const referral =
    decision !== undefined &&
    (decision.readiness.status === "UNSUPPORTED" || decision.errors.some((e) => e.code === "HUMAN_REFERRAL"));

  return (
    <Panel id="readiness" title={copy.readiness.title} busy={state.pending}>
      {!decision ? (
        <p className="empty">{copy.readiness.empty}</p>
      ) : (
        <>
          <p className={`status status-${decision.readiness.status}`} data-testid="readiness-status">
            {copy.readiness.status[decision.readiness.status] ?? decision.readiness.status}{" "}
            <span className="code">({decision.readiness.status})</span>
          </p>
          {referral && (
            <p className="notice" role="status" data-testid="human-referral">
              {copy.readiness.humanReferral}
            </p>
          )}
          {!referral && (
            <>
              <h3>{copy.readiness.rules}</h3>
              <ul className="rules">
                {decision.readiness.rules.map((rule) => (
                  <li key={rule.rule_id}>
                    {rule.rule_id}: {rule.result}
                  </li>
                ))}
              </ul>
              <h3>{copy.readiness.blockers}</h3>
              {(() => {
                const blockers = mergedBlockers(decision.readiness.blockers, decision.pending_blockers);
                if (blockers.length === 0) return <p className="empty">{copy.readiness.noBlockers}</p>;
                return GROUPS.map(({ resolution, label }) => {
                  const items = blockers.filter((b) => b.resolution === resolution);
                  if (items.length === 0) return null;
                  return (
                    <div key={resolution} className="blocker-group" data-resolution={resolution}>
                      <h4>{label}</h4>
                      <ul>
                        {items.map((b, i) => (
                          <li key={i}>
                            {fieldLabel(b.field)} ({b.type}
                            {b.rule_id ? `, ${b.rule_id}` : ""})
                          </li>
                        ))}
                      </ul>
                    </div>
                  );
                });
              })()}
            </>
          )}
          {decision.readiness.errors.length > 0 && (
            <>
              <h3>{copy.readiness.errors}</h3>
              <ul>
                {decision.readiness.errors.map((e, i) => (
                  <li key={i}>
                    {e.rule_id}: {e.code}
                  </li>
                ))}
              </ul>
            </>
          )}
          {!referral && decision.errors.length > 0 && (
            <ul className="response-errors">
              {decision.errors.map((e, i) => (
                <li key={i}>{e.code}</li>
              ))}
            </ul>
          )}
        </>
      )}
    </Panel>
  );
}
