import { copy } from "../copy/pt-BR";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";

export function TopicsPanel() {
  const { state, actions } = useSession();
  const decision = latestRun(state)?.decision;
  const referral =
    decision !== undefined &&
    (decision.readiness.status === "UNSUPPORTED" || decision.errors.some((e) => e.code === "HUMAN_REFERRAL"));
  const topics = referral ? [] : (decision?.investigation_topics ?? []);

  return (
    <Panel id="topics" title={copy.topics.title} busy={state.pending} headingLevel={3}>
      {topics.length === 0 ? (
        <p className="empty">{copy.topics.empty}</p>
      ) : (
        <ul className="topics">
          {topics.map((topic) => (
            <li key={topic.code} className="card topic">
              <h3>{topic.title}</h3>
              <p>{topic.description}</p>
              <p className="question">
                <span className="meta">{copy.topics.question}: </span>
                {topic.question}
              </p>
              <button type="button" onClick={() => actions.setDraft(topic.question)}>
                {copy.topics.use}
                <span className="sr-only"> {topic.title}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
