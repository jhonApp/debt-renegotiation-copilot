import { ConversationPanel } from "./components/ConversationPanel";
import { DisclaimerBanner } from "./components/DisclaimerBanner";
import { EvidencePanel } from "./components/EvidencePanel";
import { Header } from "./components/Header";
import { ReadinessPanel } from "./components/ReadinessPanel";
import { TopicsPanel } from "./components/TopicsPanel";
import { copy } from "./copy/pt-BR";
import { errorCopy } from "./api/errors";
import { latestRun } from "./state/reducer";
import { useSession } from "./state/SessionContext";

/** Results and errors are announced here (polite) for screen readers. */
function LiveRegion() {
  const { state } = useSession();
  const run = latestRun(state);
  let text = "";
  if (state.error) text = errorCopy(state.error.error);
  else if (run) {
    const status = run.decision.readiness.status;
    text = copy.conversation.outcome(
      status,
      copy.conversation.routes[status] ?? "-",
      run.decision.investigation_topics.length,
    );
  }
  return (
    <div role="status" aria-live="polite" className="sr-only" data-testid="live-region">
      {text}
    </div>
  );
}

export default function App() {
  return (
    <div className="app">
      <DisclaimerBanner />
      <Header />
      <LiveRegion />
      <main className="layout">
        <div className="column">
          <ConversationPanel />
        </div>
        <div className="column">
          <ReadinessPanel />
          <EvidencePanel />
          <TopicsPanel />
        </div>
      </main>
    </div>
  );
}
