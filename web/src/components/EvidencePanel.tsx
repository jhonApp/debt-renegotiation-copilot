import { copy } from "../copy/pt-BR";
import { fieldLabel, formatFactValue } from "../lib/fields";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";
import { Icon } from "./ui/Icon";

/** Facts, hypotheses and conflicts are three kinds with different labels and shapes. */
export function EvidencePanel() {
  const { state, actions } = useSession();
  const run = latestRun(state);
  const evidence = run?.decision.evidence;
  const empty =
    !evidence ||
    (evidence.facts.length === 0 && evidence.hypotheses.length === 0 && evidence.conflicts.length === 0);

  return (
    <Panel id="evidence" title={copy.evidence.title} busy={state.pending}>
      {empty ? (
        <p className="empty">{copy.evidence.empty}</p>
      ) : (
        <>
          <h3 className="section-label">{copy.evidence.facts}</h3>
          {evidence.facts.length === 0 && <p className="empty">{copy.evidence.noFacts}</p>}
          <ul className="evidence-list">
            {evidence.facts.map((fact, i) => (
              <li key={`f${i}`} className="item fact" data-kind="fact">
                <span className="tag tag-fact">
                  <Icon name="check" size={12} />
                  {copy.evidence.fact}
                </span>{" "}
                <strong>{fieldLabel(fact.field)}</strong>: {formatFactValue(fact.field, fact.value)}
                <div className="meta">
                  {copy.evidence.source}: {fact.source} ·{" "}
                  {fact.confirmed ? copy.evidence.confirmed : copy.evidence.notConfirmed}
                </div>
                <button
                  type="button"
                  className="link"
                  onClick={() => actions.setDraft(copy.evidence.correctPrefix(fact.field))}
                >
                  {copy.evidence.correct}
                  <span className="sr-only"> {fieldLabel(fact.field)}</span>
                </button>
              </li>
            ))}
          </ul>

          <h3 className="section-label">{copy.evidence.hypotheses}</h3>
          {evidence.hypotheses.length === 0 && <p className="empty">{copy.evidence.noHypotheses}</p>}
          <ul className="evidence-list">
            {evidence.hypotheses.map((h, i) => (
              <li key={`h${i}`} className="item hypothesis" data-kind="hypothesis">
                <span className="tag tag-hypothesis">
                  <Icon name="dash" size={12} />
                  {copy.evidence.hypothesis}
                </span> {h.statement}
                <div className="meta">{h.evidence_refs.join(", ")}</div>
                <button
                  type="button"
                  className="link"
                  onClick={() => actions.setDraft(copy.evidence.correctPrefix(h.statement.slice(0, 60)))}
                >
                  {copy.evidence.correct}
                  <span className="sr-only"> hipótese</span>
                </button>
              </li>
            ))}
          </ul>

          <h3 className="section-label">{copy.evidence.conflicts}</h3>
          {evidence.conflicts.length === 0 && <p className="empty">{copy.evidence.noConflicts}</p>}
          <ul className="evidence-list">
            {evidence.conflicts.map((c, i) => (
              <li key={`c${i}`} className="item conflict" data-kind="conflict">
                <span className="tag tag-conflict">
                  <Icon name="bang" size={14} />
                  {copy.evidence.conflict}
                </span>{" "}
                <strong>{fieldLabel(c.field)}</strong>
                {c.blocking && (
                  <span className="tag tag-blocking">
                    <Icon name="x" size={12} />
                    {copy.evidence.blocking}
                  </span>
                )}
                <div className="meta">{c.sources.join(" × ")}</div>
              </li>
            ))}
          </ul>
        </>
      )}
    </Panel>
  );
}
