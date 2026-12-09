import { useState } from "react";
import { errorCopy } from "../api/errors";
import { API_BASE_URL } from "../config/env";
import { copy } from "../copy/pt-BR";
import { useSession } from "../state/SessionContext";
import { Icon } from "./ui/Icon";

/** Retry makes sense only where the same message may succeed later (never for 400, 401, 403). */
function retryable(status: number | null, kind: string): boolean {
  if (kind !== "http") return true;
  return status === null || status === 409 || status >= 500;
}

/** Copies the trace id (never customer data) to the clipboard; hidden where the clipboard API is missing. */
function CopyTrace({ traceId }: { traceId: string }) {
  const [done, setDone] = useState(false);
  if (typeof navigator === "undefined" || !navigator.clipboard) return null;
  const onCopy = () => {
    void navigator.clipboard.writeText(traceId).then(() => setDone(true));
  };
  return (
    <button type="button" className="pill-small" onClick={onCopy}>
      {done ? copy.copiedTrace : copy.copyTrace}
      <span className="sr-only"> {copy.error.traceId}</span>
    </button>
  );
}

export function ErrorBanner() {
  const { state, actions } = useSession();
  const failure = state.error;
  if (!failure) return null;
  const { error } = failure;
  const denied = error.kind === "http" && error.status === 403;
  return (
    <div className={denied ? "error-banner access-denied" : "error-banner"} role="alert" data-testid="error-banner">
      {denied && (
        <span className="giant-403" aria-hidden="true">
          {copy.accessDeniedCode}
        </span>
      )}
      <div className="error-body">
        <p className="error-title">
          <Icon name="bang" size={28} />
          <strong>{errorCopy(error)}</strong>
        </p>
        {error.kind === "network" && (
          <div className="trace">
            {copy.error.apiUrl}: {API_BASE_URL}
          </div>
        )}
        {error.traceId && (
          <div className="trace">
            {copy.error.traceId}: <code>{error.traceId}</code> <CopyTrace traceId={error.traceId} />
          </div>
        )}
        {retryable(error.status, error.kind) && (
          <button type="button" className="primary" onClick={() => void actions.retry()} disabled={state.pending}>
            {copy.retry}
          </button>
        )}
      </div>
    </div>
  );
}
