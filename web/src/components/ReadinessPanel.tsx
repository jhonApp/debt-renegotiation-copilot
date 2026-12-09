import type { Blocker } from "../api/types";
import { copy } from "../copy/pt-BR";
import { fieldLabel } from "../lib/fields";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";
import { Icon, type IconName } from "./ui/Icon";
import { RuleDonut } from "./ui/RuleDonut";
import { StatusChip } from "./ui/StatusChip";

const GROUPS: { resolution: Blocker["resolution"]; label: string }[] = [
  { resolution: "ASK_CUSTOMER", label: copy.readiness.askCustomer },
  { resolution: "REFRESH_SYSTEM", label: copy.readiness.refreshSystem },
  { resolution: "HUMAN_REVIEW", label: copy.readiness.humanReview },
];

const RULE_ICON: Record<string, IconName> = { PASS: "check", BLOCK: "x", SKIPPED: "dash" };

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
        <p className="empty idle">{copy.readiness.empty}</p>
      ) : (
        <>
          <StatusChip status={decision.readiness.status} />
          <p className="callout">{copy.readiness.callout[decision.readiness.status] ?? ""}</p>
          {referral && (
            <p className="notice" role="status" data-testid="human-referral">
              {copy.readiness.humanReferral}
            </p>
          )}
          {!referral && (
            <>
              <h3 className="section-label">{copy.readiness.rules}</h3>
              <div className="rules-row">
                <RuleDonut rules={decision.readiness.rules} status={decision.readiness.status} />
                <ul className="rules">
                  {decision.readiness.rules.map((rule) => (
                    <li key={rule.rule_id} className={`rule-pill rule-${rule.result}`}>
                      <span className="rule-disc">
                        <Icon name={RULE_ICON[rule.result] ?? "dash"} size={16} />
                      </span>
                      <span className="rule-text">
                        <strong>{rule.rule_id}</strong>
                        {copy.readiness.ruleDescriptors[rule.rule_id] && (
                          <span className="meta"> {copy.readiness.ruleDescriptors[rule.rule_id]}</span>
                        )}
                      </span>
                      <span className="rule-result">
                        {copy.readiness.ruleResults[rule.result] ?? rule.result} <span className="code">({rule.result})</span>
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
              <h3 className="section-label">{copy.readiness.blockers}</h3>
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
