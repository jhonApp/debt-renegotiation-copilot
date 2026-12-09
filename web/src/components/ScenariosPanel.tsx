import { DISCLAIMER, copy } from "../copy/pt-BR";
import { scenarioName } from "../lib/labels";
import { formatCents, formatCentsParts } from "../lib/money";
import { capacityScale } from "../lib/visuals";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";
import { CapacityBar } from "./ui/CapacityBar";
import { CapacityLabel } from "./ui/CapacityLabel";
import { Icon } from "./ui/Icon";
import { ScenariosSkeleton } from "./ui/Skeletons";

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
    // One scale for every card of this response (ADR-017); geometry only, never shown or used to decide.
    const scale = capacityScale(simulation.scenarios, simulation.monthly_capacity_cents);
    body = (
      <>
        <ul className="scenario-list">
          {simulation.scenarios.map((s) => {
            const name = scenarioName(s.label, s.term_months);
            const cut = name !== s.label;
            const price = formatCentsParts(s.installment_cents);
            return (
              <li key={s.condition_id} className="scenario" data-testid="scenario">
                <div className="scenario-head">
                  <strong className="scenario-name" aria-hidden={cut ? "true" : undefined}>
                    {name}
                  </strong>
                  {cut && <span className="sr-only">{s.label}</span>}
                  <span className="sr-only">
                    {copy.scenarios.term}: {copy.scenarios.months(s.term_months)}
                  </span>
                  <span className="scenario-months" aria-hidden="true">
                    {copy.scenarios.months(s.term_months)}
                  </span>
                </div>
                <div>
                  <span className="price-label" aria-hidden="true">
                    {copy.scenarios.monthlyInstallment}
                  </span>
                  <span className="sr-only">
                    {copy.scenarios.installment}: {formatCents(s.installment_cents)}
                  </span>
                  <div className="price" aria-hidden="true">
                    <span className="price-symbol">{price.symbol}</span>
                    <span className="price-value">{price.number}</span>
                  </div>
                </div>
                {scale !== null && (
                  <div className="capacity">
                    <CapacityBar
                      installmentCents={s.installment_cents}
                      capacityCents={simulation.monthly_capacity_cents}
                      scale={scale}
                    />
                    <CapacityLabel capacityCents={simulation.monthly_capacity_cents} scale={scale} />
                  </div>
                )}
                <span className={s.fits_capacity ? "badge badge-fits" : "badge badge-nofit"}>
                  <Icon name={s.fits_capacity ? "check" : "x"} size={14} />
                  {s.fits_capacity ? copy.scenarios.fits : copy.scenarios.notFits}
                </span>
                <dl className="totals">
                  <dt>{copy.scenarios.charges}</dt>
                  <dd>{formatCents(s.charges_cents)}</dd>
                  <dt>{copy.scenarios.total}</dt>
                  <dd className="strong">{formatCents(s.total_cents)}</dd>
                </dl>
              </li>
            );
          })}
        </ul>
        <p className="indicator-note">
          <Icon name="sparkle" size={16} />
          <span>{copy.scenarios.indicatorNote}</span>
        </p>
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
    <Panel id="scenarios" title={copy.scenarios.title} busy={state.pending} skeleton={<ScenariosSkeleton />}>
      {body}
      <p className="scenario-disclaimer">
        <Icon name="info" size={16} />
        {DISCLAIMER}
      </p>
    </Panel>
  );
}
