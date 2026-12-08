import { useEffect, useState } from "react";
import type { ApiClient } from "../api/client";
import { ApiError } from "../api/errors";
import type { DebugRun, Metrics, RunsList } from "../api/types";

export interface DebugView {
  loading: boolean;
  disabled: boolean; // the server answered 404: the debug routes are off
  error: string | null; // an error code, never server text
  run: DebugRun | null;
  runs: RunsList | null;
  metrics: Metrics | null;
}

const IDLE: DebugView = { loading: false, disabled: false, error: null, run: null, runs: null, metrics: null };

/** Fetches the run, the runs list and the metrics after each reply, only while the toggle is on. */
export function useDebugRun(
  client: ApiClient,
  enabled: boolean,
  managerId: string,
  sessionId: string,
  traceId: string | null,
): DebugView {
  const [view, setView] = useState<DebugView>(IDLE);

  useEffect(() => {
    if (!enabled || !traceId) {
      setView(IDLE);
      return;
    }
    let alive = true;
    setView({ ...IDLE, loading: true });
    Promise.all([
      client.getRun(managerId, traceId),
      client.listRuns(managerId, sessionId),
      client.getMetrics(managerId),
    ])
      .then(([run, runs, metrics]) => {
        if (alive) setView({ ...IDLE, run, runs, metrics });
      })
      .catch((error: unknown) => {
        if (!alive) return;
        if (error instanceof ApiError && error.status === 404) {
          setView({ ...IDLE, disabled: true });
        } else {
          setView({ ...IDLE, error: error instanceof ApiError ? error.code : "INTERNAL" });
        }
      });
    return () => {
      alive = false;
    };
  }, [client, enabled, managerId, sessionId, traceId]);

  return view;
}
