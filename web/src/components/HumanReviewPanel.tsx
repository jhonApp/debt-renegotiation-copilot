import { useEffect, useState } from "react";
import { MAX_NOTE_LENGTH } from "../config/env";
import { DECISION_LABEL, copy } from "../copy/pt-BR";
import { formatTimestamp } from "../lib/time";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";
import { Icon } from "./ui/Icon";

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
      <div className="review-top">
        <Icon name="sparkle" size={18} />
        <span className="review-sentence">{DECISION_LABEL}</span>
      </div>
      <fieldset className={scenarios.length === 0 ? "review-options disabled" : "review-options"}>
        <legend className="sr-only">{copy.review.choose}</legend>
        {scenarios.map((s) => (
          <label key={s.condition_id} className={choice === s.condition_id ? "review-option on" : "review-option"}>
            <input
              type="radio"
              name="scenario-choice"
              value={s.condition_id}
              checked={choice === s.condition_id}
              onChange={() => setChoice(s.condition_id)}
            />
            <span>{s.label}</span>
          </label>
        ))}
        <label className={choice === NONE && scenarios.length > 0 ? "review-option on" : "review-option"}>
          <input
            type="radio"
            name="scenario-choice"
            value={NONE}
            checked={choice === NONE}
            disabled={scenarios.length === 0}
            onChange={() => setChoice(NONE)}
          />
          <span>{copy.review.none}</span>
        </label>
      </fieldset>
      {scenarios.length === 0 && <span className="review-hint">{copy.review.noScenarioChoice}</span>}
      <div className="note-field">
        <label className="note-label" htmlFor="review-note">
          {copy.review.note}
        </label>
        <textarea
          id="review-note"
          rows={2}
          maxLength={MAX_NOTE_LENGTH}
          value={note}
          onChange={(e) => setNote(e.target.value.slice(0, MAX_NOTE_LENGTH))}
        />
        <span className="counter">
          {note.length}/{MAX_NOTE_LENGTH}
        </span>
      </div>
      <button type="button" className="primary register" disabled={!run} onClick={register}>
        {copy.review.register}
      </button>
      <h3 className="section-label">{copy.review.registered}</h3>
      {state.decisions.length === 0 ? (
        <span className="review-empty">{copy.review.empty}</span>
      ) : (
        <ul className="decisions">
          {state.decisions.map((d) => (
            <li key={d.id} className="decision-card" data-testid="decision">
              <strong>
                <Icon name="check" size={14} />
                {DECISION_LABEL}
              </strong>
              <span>{d.scenarioLabel ? copy.review.chosen(d.scenarioLabel) : copy.review.nothing}</span>
              {d.note && <span>{d.note}</span>}
              <span className="decision-time">
                {formatTimestamp(d.at)} · {copy.review.onlyThisScreen}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
