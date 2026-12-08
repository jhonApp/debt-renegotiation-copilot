import { errorCopy } from "../api/errors";
import { API_BASE_URL } from "../config/env";
import { copy } from "../copy/pt-BR";
import { useSession } from "../state/SessionContext";

/** Retry makes sense only where the same message may succeed later (never for 400, 401, 403). */
function retryable(status: number | null, kind: string): boolean {
  if (kind !== "http") return true;
  return status === null || status === 409 || status >= 500;
}

export function ErrorBanner() {
  const { state, actions } = useSession();
  const failure = state.error;
  if (!failure) return null;
  const { error } = failure;
  return (
    <div className="error-banner" role="alert" data-testid="error-banner">
      <strong>{errorCopy(error)}</strong>
      {error.kind === "network" && (
        <div className="trace">
          {copy.error.apiUrl}: {API_BASE_URL}
        </div>
      )}
      {error.traceId && (
        <div className="trace">
          {copy.error.traceId}: <code>{error.traceId}</code>
        </div>
      )}
      {retryable(error.status, error.kind) && (
        <button type="button" onClick={() => void actions.retry()} disabled={state.pending}>
          {copy.retry}
        </button>
      )}
    </div>
  );
}
