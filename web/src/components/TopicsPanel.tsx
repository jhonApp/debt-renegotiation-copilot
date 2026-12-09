import { copy } from "../copy/pt-BR";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";
import { Icon } from "./ui/Icon";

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
        <p className="empty evidence-empty">{copy.topics.empty}</p>
      ) : (
        <ul className="topics">
          {topics.map((topic) => (
            <li key={topic.code} className="topic-row">
              <Icon name="sparkle" size={16} />
              <h3 className="topic-title">{topic.title}</h3>
              <button type="button" className="topic-chip" onClick={() => actions.setDraft(topic.question)}>
                {copy.topics.use}
                <span className="sr-only"> {topic.title}</span>
              </button>
              <div className="topic-detail">
                <p>{topic.description}</p>
                <p className="question">
                  <span className="meta">{copy.topics.question}: </span>
                  {topic.question}
                </p>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
