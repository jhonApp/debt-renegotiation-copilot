import { DISCLAIMER, copy } from "../copy/pt-BR";
import { formatCents } from "../lib/money";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";

/** Simulation scenarios. Numbers are shown only when the simulation succeeded; none is hidden. */
export function ScenariosPanel() {
  const { state } = useSession();
  const decision = latestRun(state)?.decision;
  const simulation = decision?.simulation ?? null;

  let body;
  if (!decision) {
    body = <p className="empty">{copy.scenarios.empty}</p>;
  } else if (simulation === null) {
    body = <p className="empty">{copy.scenarios.notSimulated}</p>;
  } else if (simulation.status === "SUCCESS") {
    body = (
      <>
        <ul className="scenario-list">
          {simulation.scenarios.map((s) => (
            <li key={s.condition_id} className="card scenario" data-testid="scenario">
              <h3>{s.label}</h3>
              <span>
                {copy.scenarios.term}: {copy.scenarios.months(s.term_months)}
              </span>
              <span>
                {copy.scenarios.installment}: {formatCents(s.installment_cents)}
              </span>
              <span>
                {copy.scenarios.charges}: {formatCents(s.charges_cents)}
              </span>
              <span>
                {copy.scenarios.total}: {formatCents(s.total_cents)}
              </span>
              <span className={s.fits_capacity ? "badge badge-fits" : "badge badge-nofit"}>
                {s.fits_capacity ? copy.scenarios.fits : copy.scenarios.notFits}
              </span>
            </li>
          ))}
        </ul>
        <p className="meta">{copy.scenarios.indicatorNote}</p>
      </>
    );
  } else {
    const message =
      simulation.status === "STALE_CONTEXT"
        ? copy.scenarios.staleContext
        : simulation.status === "NO_SCENARIOS"
          ? copy.scenarios.noScenarios
          : copy.scenarios.error;
    body = (
      <p className="notice" role="status" data-testid="simulation-message">
        {message}
      </p>
    );
  }

  return (
    <Panel id="scenarios" title={copy.scenarios.title} busy={state.pending}>
      <p className="scenario-disclaimer">{DISCLAIMER}</p>
      {body}
    </Panel>
  );
}
