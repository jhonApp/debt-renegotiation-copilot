import { ConversationPanel } from "./components/ConversationPanel";
import { DisclaimerBanner } from "./components/DisclaimerBanner";
import { DebugPanel } from "./components/DebugPanel";
import { AccessDenied, ErrorBanner } from "./components/ErrorBanner";
import { EvidencePanel } from "./components/EvidencePanel";
import { Header } from "./components/Header";
import { HumanReviewPanel } from "./components/HumanReviewPanel";
import { ReadinessPanel } from "./components/ReadinessPanel";
import { ScenariosPanel } from "./components/ScenariosPanel";
import { TopicsPanel } from "./components/TopicsPanel";
import { copy } from "./copy/pt-BR";
import { errorCopy, isAccessDenied } from "./api/errors";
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
  const { state } = useSession();
  const denied = state.error !== null && isAccessDenied(state.error.error);
  return (
    <div className="app">
      <DisclaimerBanner />
      <div className="frame">
        <Header />
        <LiveRegion />
        <ErrorBanner />
        <main>
          {denied && state.error ? (
            <AccessDenied error={state.error.error} />
          ) : (
          <div className="layout">
            <div className="col-left">
              <ConversationPanel />
              <HumanReviewPanel />
            </div>
            <div className="col-centre">
              <ReadinessPanel />
              <div className="centre-block">
                <EvidencePanel />
                <TopicsPanel />
              </div>
            </div>
            <div className="col-right">
              <ScenariosPanel />
            </div>
          </div>
          )}
        </main>
        <div className="footer">
          <DebugPanel />
        </div>
      </div>
    </div>
  );
}
