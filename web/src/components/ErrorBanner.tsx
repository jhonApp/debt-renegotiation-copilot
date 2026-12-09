import { useState } from "react";
import { type ApiError, errorCopy, isAccessDenied } from "../api/errors";
import { API_BASE_URL } from "../config/env";
import { copy } from "../copy/pt-BR";
import { useSession } from "../state/SessionContext";
import { Icon } from "./ui/Icon";

/** Retry makes sense only where the same message may succeed later (never for 400, 401, 403). */
function retryable(status: number | null, kind: string): boolean {
  if (kind !== "http") return true;
  return status === null || status === 409 || status >= 500;
}

const clipboardAvailable = () => typeof navigator !== "undefined" && Boolean(navigator.clipboard);

/** Copies the trace id (never customer data) to the clipboard; hidden where the clipboard API is missing. */
function useCopyTrace(traceId: string) {
  const [done, setDone] = useState(false);
  const onCopy = () => {
    void navigator.clipboard.writeText(traceId).then(() => setDone(true));
  };
  return { done, onCopy };
}

/** "id de rastreio <id> copiar" pill of the error banner; plain text where the clipboard API is missing. */
function TracePill({ traceId }: { traceId: string }) {
  const { done, onCopy } = useCopyTrace(traceId);
  if (!clipboardAvailable()) {
    return (
      <span className="copy-trace-plain">
        <span className="trace-key">{copy.error.traceShort}</span> <strong className="trace-id">{traceId}</strong>
      </span>
    );
  }
  return (
    <button type="button" className="copy-trace" onClick={onCopy}>
      <span className="trace-key">{copy.error.traceShort}</span>
      <strong className="trace-id">{traceId}</strong>
      <span>{done ? copy.copiedTrace : copy.copyTrace}</span>
    </button>
  );
}

/** Last word of the title on the orange bar (ADR-017: orange is a fill, never text colour). */
function highlightLast(text: string) {
  const at = text.lastIndexOf(" ");
  if (at < 0) return <span className="hl">{text}</span>;
  return (
    <>
      {text.slice(0, at + 1)}
      <span className="hl">{text.slice(at + 1)}</span>
    </>
  );
}

/** 403: replaces the panel grid. Real copy, error code and trace id; no customer data, no retry. */
export function AccessDenied({ error }: { error: ApiError }) {
  const { done, onCopy } = useCopyTrace(error.traceId ?? "");
  return (
    <section className="access-view access-denied error-banner-403" role="alert" data-testid="error-banner">
      <div className="giant-403" aria-hidden="true">
        {copy.accessDeniedCode}
      </div>
      <h2 className="access-title">{highlightLast(errorCopy(error))}</h2>
      <p className="access-text">{copy.error.accessText}</p>
      <div className="access-trace">
        <span className="access-pill">
          <Icon name="forbidden" size={16} />
          {error.code}
          {error.traceId ? ` · ${error.traceId}` : ""}
        </span>
        {error.traceId && clipboardAvailable() && (
          <button type="button" className="copy-pill" onClick={onCopy}>
            {done ? copy.copiedTrace : copy.copyTrace}
            <span className="sr-only"> {copy.error.traceId}</span>
          </button>
        )}
      </div>
    </section>
  );
}

export function ErrorBanner() {
  const { state, actions } = useSession();
  const failure = state.error;
  if (!failure || isAccessDenied(failure.error)) return null;
  const { error } = failure;
  return (
    <div className="error-banner" role="alert" data-testid="error-banner">
      <div className="error-main">
        <span className="error-disc" aria-hidden="true">
          !
        </span>
        <div className="error-text">
          <span className="error-title-text">{errorCopy(error)}</span>
          <span className="error-message">
            {error.kind === "network" ? `${copy.error.apiUrl}: ${API_BASE_URL}` : copy.error.nothingRecorded}
          </span>
        </div>
      </div>
      <div className="error-actions">
        {error.traceId && <TracePill traceId={error.traceId} />}
        {retryable(error.status, error.kind) && (
          <button type="button" className="retry" onClick={() => void actions.retry()} disabled={state.pending}>
            <Icon name="refresh" size={16} />
            {copy.retry}
          </button>
        )}
      </div>
    </div>
  );
}
