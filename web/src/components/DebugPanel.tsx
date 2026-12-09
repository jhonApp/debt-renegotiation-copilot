import { useState } from "react";
import type { DebugEvent } from "../api/types";
import { DEBUG_DISABLED, copy } from "../copy/pt-BR";
import { useDebugRun } from "../hooks/useDebugRun";
import { formatDuration } from "../lib/time";
import { costOf, timelineLayout, tokensOf } from "../lib/visuals";
import { latestRun } from "../state/reducer";
import { useSession } from "../state/SessionContext";
import { Panel } from "./Panel";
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

  return (
    <Panel id="debug" title={copy.debug.title}>
      <label className="toggle">
        <input
          type="checkbox"
          checked={state.debug}
          onChange={(e) => actions.setDebug(e.target.checked)}
        />{" "}
        {copy.debug.toggle}
      </label>
      {!state.debug && <p className="empty">{copy.debug.off}</p>}
      {state.debug && view.disabled && (
        <p className="notice" role="status">
          {DEBUG_DISABLED}
        </p>
      )}
      {state.debug && !view.disabled && (
        <>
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
          {!view.loading && !view.error && !view.run && <p className="empty">{copy.debug.empty}</p>}
          {tab === "timeline" && view.run && (
            <table className="debug-table" data-testid="timeline">
              <thead>
                <tr>
                  <th>{copy.debug.columns.step}</th>
                  <th>{copy.debug.columns.event}</th>
                  <th>{copy.debug.columns.status}</th>
                  <th>{copy.debug.columns.bar}</th>
                  <th>{copy.debug.columns.duration}</th>
                  <th>{copy.debug.columns.tokens}</th>
                  <th>{copy.debug.columns.cost}</th>
                  <th>{copy.debug.columns.error}</th>
                  <th>Dados</th>
                </tr>
              </thead>
              <tbody>
                {events.map((e, i) => (
                  <tr
                    key={i}
                    className={`status-${e.status}${i === slowest ? " slowest" : ""}`}
                    data-testid="event-row"
                  >
                    <td>{e.step}</td>
                    <td>{e.event}</td>
                    <td>
                      {e.status}
                      {e.status === "error" && " (erro)"}
                      {e.status === "retry" && " (nova tentativa)"}
                    </td>
                    <td className="tl-cell">
                      <TimelineBar event={e.event} offsetPct={layout[i].offsetPct} widthPct={layout[i].widthPct} />
                    </td>
                    <td>
                      {formatDuration(e.duration_ms)}
                      {i === slowest && <span> · {copy.debug.slowest}</span>}
                    </td>
                    <td>{tokensOf(e.data) ?? "-"}</td>
                    <td>{costOf(e.data) ?? "-"}</td>
                    <td>{e.error_code ?? ""}</td>
                    <td>{dataText(e.data)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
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
        </>
      )}
    </Panel>
  );
}
