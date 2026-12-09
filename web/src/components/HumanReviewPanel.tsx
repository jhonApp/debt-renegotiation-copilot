import { useEffect, useState } from "react";
import { MAX_NOTE_LENGTH } from "../config/env";
import { DECISION_LABEL, copy } from "../copy/pt-BR";
import { formatTimestamp } from "../lib/time";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";

const NONE = "__none__";

/** The manager's decision lives in memory only and is never sent to the API (ADR-016). */
export function HumanReviewPanel() {
  const { state, actions } = useSession();
  const run = latestRun(state);
  const simulation = run?.decision.simulation ?? null;
  const scenarios = simulation?.status === "SUCCESS" ? simulation.scenarios : [];
  const [choice, setChoice] = useState(NONE);
  const [note, setNote] = useState("");

  // A new reply makes an earlier scenario choice stale.
  useEffect(() => {
    setChoice(NONE);
  }, [run?.id]);

  const register = () => {
    const picked = scenarios.find((s) => s.condition_id === choice);
    actions.registerDecision(picked ? picked.label : null, note);
    setChoice(NONE);
    setNote("");
  };

  return (
    <Panel id="review" title={copy.review.title}>
      <p className="meta">{DECISION_LABEL}</p>
      <fieldset>
        <legend>{copy.review.choose}</legend>
        {scenarios.length === 0 && <p className="empty">{copy.review.noScenarioChoice}</p>}
        {scenarios.map((s) => (
          <label key={s.condition_id} className="radio">
            <input
              type="radio"
              name="scenario-choice"
              value={s.condition_id}
              checked={choice === s.condition_id}
              onChange={() => setChoice(s.condition_id)}
            />{" "}
            {s.label}
          </label>
        ))}
        <label className="radio">
          <input
            type="radio"
            name="scenario-choice"
            value={NONE}
            checked={choice === NONE}
            onChange={() => setChoice(NONE)}
          />{" "}
          {copy.review.none}
        </label>
      </fieldset>
      <label htmlFor="review-note">{copy.review.note}</label>
      <textarea
        id="review-note"
        rows={2}
        maxLength={MAX_NOTE_LENGTH}
        value={note}
        onChange={(e) => setNote(e.target.value.slice(0, MAX_NOTE_LENGTH))}
      />
      <div className="composer-row">
        <span className="counter">
          {note.length}/{MAX_NOTE_LENGTH}
        </span>
        <button type="button" className="primary" disabled={!run} onClick={register}>
          {copy.review.register}
        </button>
      </div>
      <h3>{copy.review.registered}</h3>
      {state.decisions.length === 0 ? (
        <p className="empty">{copy.review.empty}</p>
      ) : (
        <ul className="decisions">
          {state.decisions.map((d) => (
            <li key={d.id} className="card" data-testid="decision">
              <strong>{DECISION_LABEL}</strong>
              <div>{d.scenarioLabel ? copy.review.chosen(d.scenarioLabel) : copy.review.nothing}</div>
              {d.note && <div>{d.note}</div>}
              <div className="meta">{formatTimestamp(d.at)}</div>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
