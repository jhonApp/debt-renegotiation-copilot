import { useEffect, useRef, type KeyboardEvent } from "react";
import { MAX_MESSAGE_LENGTH } from "../config/env";
import { copy } from "../copy/pt-BR";
import { useSession } from "../state/SessionContext";
import { isAccessDenied } from "../api/errors";
import { Panel } from "./Panel";
import { Icon } from "./ui/Icon";

export function ConversationPanel() {
  const { state, actions } = useSession();
  const input = useRef<HTMLTextAreaElement>(null);
  const length = state.draft.length;
  const blank = state.draft.trim().length === 0;
  const tooLong = length > MAX_MESSAGE_LENGTH;
  const canSend = !state.pending && !blank && !tooLong;

  // A topic question or a correction fills the draft from another panel: put the cursor there.
  const lastDraft = useRef(state.draft);
  useEffect(() => {
    if (state.draft !== lastDraft.current && state.draft.length > 0 && document.activeElement !== input.current) {
      input.current?.focus();
    }
    lastDraft.current = state.draft;
  }, [state.draft]);

  const submit = () => {
    if (canSend) void actions.send(state.draft);
  };
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <Panel id="conversation" title={copy.conversation.title}>
      <div className="messages" role="log" aria-live="off" aria-busy={state.pending}>
        {state.messages.length === 0 && <p className="empty idle">{copy.conversation.empty}</p>}
        {state.messages.map((message, index) => {
          const run = state.runs.find((r) => r.messageId === message.id);
          // "Não enviada": the last message when the send failed for a reason other than access (the grid is gone then)
          const failed = !run && index === state.messages.length - 1 && state.error !== null && !isAccessDenied(state.error.error);
          return (
            <div key={message.id} className="message">
              <span className="message-caption">{copy.conversation.caption(index + 1)}</span>
              <div className="bubble">{message.text}</div>
              {failed && (
                <span className="unsent">
                  <Icon name="warning" size={14} />
                  {copy.conversation.unsent}
                </span>
              )}
              {run && (
                <p className="outcome">
                  {copy.conversation.outcome(
                    run.decision.readiness.status,
                    copy.conversation.routes[run.decision.readiness.status] ?? "-",
                    run.decision.investigation_topics.length,
                  )}
                </p>
              )}
            </div>
          );
        })}
      </div>
      <div className="composer">
        <label htmlFor="message-input">{copy.conversation.inputLabel}</label>
        <textarea
          id="message-input"
          ref={input}
          rows={3}
          placeholder={copy.conversation.placeholder}
          value={state.draft}
          aria-describedby="message-counter"
          onChange={(e) => actions.setDraft(e.target.value)}
          onKeyDown={onKeyDown}
        />
        <div className="composer-row">
          <span id="message-counter" className={tooLong ? "counter over" : "counter"}>
            {copy.conversation.counter(length, MAX_MESSAGE_LENGTH)}
          </span>
          <button type="button" className={state.pending ? "primary busy" : "primary"} disabled={!canSend} onClick={submit}>
            {state.pending ? (
              <>
                <span className="spinner" aria-hidden="true" /> {copy.conversation.sending}
              </>
            ) : (
              copy.conversation.send
            )}
          </button>
        </div>
      </div>
    </Panel>
  );
}
