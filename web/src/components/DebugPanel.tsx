import { useState } from "react";
import type { DebugEvent } from "../api/types";
import { DEBUG_DISABLED, DISCLAIMER, copy } from "../copy/pt-BR";
import { useDebugRun } from "../hooks/useDebugRun";
import { formatDuration } from "../lib/time";
import { costOf, timelineLayout, tokensOf } from "../lib/visuals";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";
import { Icon } from "./ui/Icon";
import { TimelineBar } from "./ui/TimelineBars";

type Tab = "timeline" | "runs" | "metrics";
const MAX_VALUE = 80;

function short(value: string): string {
  return value.length > MAX_VALUE ? `${value.slice(0, MAX_VALUE)}...` : value;
}

/** Scalar values only, as text and truncated. Objects are not expanded. */
export function dataText(data: Record<string, unknown> | undefined): string {
  if (!data) return "";
  return Object.entries(data)
    .map(([key, value]) => {
      if (value === null || ["string", "number", "boolean"].includes(typeof value)) {
        return `${key}=${short(String(value))}`;
      }
      if (Array.isArray(value) && value.every((v) => ["string", "number", "boolean"].includes(typeof v))) {
        return `${key}=${short(value.join(","))}`;
      }
      return `${key}=...`;
    })
    .join(" ");
}

function slowestIndex(events: DebugEvent[]): number {
  let best = -1;
  let max = -1;
  events.forEach((e, i) => {
    if (typeof e.duration_ms === "number" && e.duration_ms > max) {
      max = e.duration_ms;
      best = i;
    }
  });
  return best;
}

export function DebugPanel() {
  const { state, actions, client } = useSession();
  const [tab, setTab] = useState<Tab>("timeline");
  const traceId = latestRun(state)?.traceId ?? null;
  const view = useDebugRun(client, state.debug, state.managerId, state.sessionId, traceId);

  const events = view.run?.events ?? [];
  const slowest = slowestIndex(events);
  const layout = timelineLayout(events);

  const run = view.run;
  return (
    <Panel id="debug" title={copy.debug.title} className="debug-footer" hideTitle>
      <div className="debug-top">
        <label className="debug-toggle">
          <input
            type="checkbox"
            aria-label={copy.debug.toggle}
            checked={state.debug}
            onChange={(e) => actions.setDebug(e.target.checked)}
          />
          <span className="debug-arrow" aria-hidden="true">
            <Icon name={state.debug ? "chevron-down" : "chevron-right"} size={14} />
          </span>
          <span aria-hidden="true">{copy.debug.toggle}</span>
          <span className="debug-state" aria-hidden="true">
            {state.debug ? copy.debug.stateOn : copy.debug.stateOff}
          </span>
        </label>
        <span className="debug-disclaimer">
          <Icon name="info" size={16} />
          {DISCLAIMER}
        </span>
      </div>
      {!state.debug && <p className="sr-only">{copy.debug.off}</p>}
      {state.debug && view.disabled && (
        <p className="notice" role="status">
          {DEBUG_DISABLED}
        </p>
      )}
      {state.debug && !view.disabled && (
        <div className="debug-body">
          <div className="tabs" role="tablist" aria-label="Seções da depuração">
            {(["timeline", "runs", "metrics"] as Tab[]).map((t) => (
              <button
                key={t}
                type="button"
                role="tab"
                aria-selected={tab === t}
                onClick={() => setTab(t)}
              >
                {t === "timeline" ? copy.debug.timeline : t === "runs" ? copy.debug.runs : copy.debug.metrics}
              </button>
            ))}
          </div>
          {view.loading && <p>{copy.debug.loading}</p>}
          {view.error && <p role="status">{view.error}</p>}
          {!view.loading && !view.error && !run && <p className="empty">{copy.debug.empty}</p>}
          {tab === "timeline" && run && (
            <div className="debug-timeline" data-testid="timeline">
              <div className="debug-head">
                <span>{copy.debug.columns.event}</span>
                <span>{copy.debug.timeline}</span>
                <span className="num">{copy.debug.columns.duration}</span>
                <span className="num">{copy.debug.columns.tokens}</span>
                <span className="num">{copy.debug.columns.cost}</span>
              </div>
              {events.map((e, i) => (
                <div
                  key={i}
                  className={`debug-row status-${e.status}${i === slowest ? " slowest" : ""}`}
                  data-testid="event-row"
                >
                  <span className="debug-name">{e.event}</span>
                  <TimelineBar event={e.event} offsetPct={layout[i].offsetPct} widthPct={layout[i].widthPct} />
                  <span className="num dur">
                    {formatDuration(e.duration_ms)}
                    {i === slowest && <span className="slowest-tag"> · {copy.debug.slowest}</span>}
                  </span>
                  <span className="num">{tokensOf(e.data) ?? "-"}</span>
                  <span className="num">{costOf(e.data) ?? "-"}</span>
                  <span className="debug-detail">
                    {[
                      e.step,
                      e.status === "error" ? `${e.status} (erro)` : e.status === "retry" ? `${e.status} (nova tentativa)` : e.status,
                      e.error_code ?? "",
                      dataText(e.data),
                    ]
                      .filter((part) => part !== "")
                      .join(" · ")}
                  </span>
                </div>
              ))}
              {traceId && (
                <div className="debug-summary">
                  {copy.debug.traceLabel} {traceId} · {copy.debug.legend}
                </div>
              )}
            </div>
          )}
          {tab === "runs" && view.runs && (
            <table className="debug-table" data-testid="runs">
              <thead>
                <tr>
                  <th>Rastreio</th>
                  <th>Status</th>
                  <th>Prontidão</th>
                  <th>Eventos</th>
                </tr>
              </thead>
              <tbody>
                {view.runs.runs.map((r) => (
                  <tr key={r.trace_id}>
                    <td>{r.trace_id}</td>
                    <td>{r.status}</td>
                    <td>{r.readiness_status ?? ""}</td>
                    <td>{r.event_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          {tab === "metrics" && view.metrics && (
            <dl data-testid="metrics">
              {Object.entries(view.metrics).map(([key, value]) => (
                <div key={key}>
                  <dt>{key}</dt>
                  <dd>
                    {short(
                      typeof value === "object" && value !== null ? JSON.stringify(value) : String(value),
                    )}
                  </dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      )}
    </Panel>
  );
}
