import { copy } from "../copy/pt-BR";
import { fieldLabel, formatFactValue } from "../lib/fields";
import { conflictSourceLabel, sourceLabel } from "../lib/labels";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";
import { EvidenceSkeleton } from "./ui/Skeletons";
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
    <Panel id="evidence" title={copy.evidence.title} busy={state.pending} skeleton={<EvidenceSkeleton />}>
      {empty ? (
        <p className="empty idle">{copy.evidence.empty}</p>
      ) : (
        <>
          <h3 className="section-label">{copy.evidence.facts}</h3>
          {evidence.facts.length === 0 && <p className="empty evidence-empty">{copy.evidence.noFacts}</p>}
          <ul className="fact-grid">
            {evidence.facts.map((fact, i) => (
              <li key={`f${i}`} className="fact-card" data-kind="fact">
                <span className="sr-only">{copy.evidence.fact}</span>
                <span className="fact-label">{fieldLabel(fact.field)}</span>
                <span className={typeof fact.value === "number" ? "fact-value" : "fact-value is-text"}>
                  {formatFactValue(fact.field, fact.value)}
                </span>
                <div className="fact-pills">
                  <span className="fact-origin">{sourceLabel(fact.source)}</span>
                  <span className={fact.confirmed ? "fact-confirmed ok" : "fact-confirmed no"}>
                    <Icon name={fact.confirmed ? "check" : "warning"} size={12} />
                    {fact.confirmed ? copy.evidence.confirmed : copy.evidence.notConfirmed}
                  </span>
                  <button
                    type="button"
                    className="correct"
                    onClick={() => actions.setDraft(copy.evidence.correctPrefix(fact.field))}
                  >
                    {copy.evidence.correct}
                    <span className="sr-only"> {fieldLabel(fact.field)}</span>
                  </button>
                </div>
              </li>
            ))}
          </ul>

          <h3 className="section-label">{copy.evidence.hypotheses}</h3>
          {evidence.hypotheses.length === 0 && <p className="empty evidence-empty">{copy.evidence.noHypotheses}</p>}
          <ul className="evidence-list">
            {evidence.hypotheses.map((h, i) => (
              <li key={`h${i}`} className="hypothesis" data-kind="hypothesis">
                <span className="hyp-badge">
                  <Icon name="warning" size={12} />
                  {copy.evidence.hypothesis}
                </span>
                <span className="hyp-text">{h.statement}</span>
                <div className="hyp-evidence">
                  <span className="hyp-evidence-label">{copy.evidence.evidences}</span>
                  {h.evidence_refs.map((ref, j) => (
                    <span key={j} className="evidence-chip">
                      {ref}
                    </span>
                  ))}
                  <button
                    type="button"
                    className="correct"
                    onClick={() => actions.setDraft(copy.evidence.correctPrefix(h.statement.slice(0, 60)))}
                  >
                    {copy.evidence.correct}
                    <span className="sr-only"> hipótese</span>
                  </button>
                </div>
              </li>
            ))}
          </ul>

          <h3 className="section-label">{copy.evidence.conflicts}</h3>
          {evidence.conflicts.length === 0 && <p className="empty evidence-empty">{copy.evidence.noConflicts}</p>}
          <ul className="evidence-list">
            {evidence.conflicts.map((c, i) => (
              <li key={`c${i}`} className="conflict" data-kind="conflict">
                <div className="conflict-title">
                  <span className="conflict-disc">
                    <Icon name="swap" size={14} />
                  </span>
                  <span>
                    <span>{copy.evidence.conflict}</span> de {fieldLabel(c.field).toLocaleLowerCase("pt-BR")}
                  </span>
                  {c.blocking && (
                    <span className="tag tag-blocking">
                      <Icon name="x" size={12} />
                      {copy.evidence.blocking}
                    </span>
                  )}
                </div>
                <div className="conflict-sources">
                  {c.sources.map((source, j) => (
                    <div key={j} className="conflict-source">
                      <span className="source-label">{conflictSourceLabel(source)}</span>
                    </div>
                  ))}
                </div>
                <span className="sr-only">{c.sources.join(" × ")}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </Panel>
  );
}
