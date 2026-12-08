import { useEffect, useRef, type KeyboardEvent } from "react";
import { MAX_MESSAGE_LENGTH } from "../config/env";
import { copy } from "../copy/pt-BR";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";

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
        {state.messages.length === 0 && <p className="empty">{copy.conversation.empty}</p>}
        {state.messages.map((message) => {
          const run = state.runs.find((r) => r.messageId === message.id);
          return (
            <div key={message.id} className="message">
              <p className="bubble">
                <span className="who">{copy.conversation.youSaid}:</span> {message.text}
              </p>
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
          value={state.draft}
          aria-describedby="message-counter"
          onChange={(e) => actions.setDraft(e.target.value)}
          onKeyDown={onKeyDown}
        />
        <div className="composer-row">
          <span id="message-counter" className={tooLong ? "counter over" : "counter"}>
            {copy.conversation.counter(length, MAX_MESSAGE_LENGTH)}
          </span>
          <button type="button" className="primary" disabled={!canSend} onClick={submit}>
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
