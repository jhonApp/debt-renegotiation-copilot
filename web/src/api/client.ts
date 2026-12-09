import { API_BASE_URL, REQUEST_TIMEOUT_MS } from "../config/env";
import { ApiError } from "./errors";
import type {
  DebugRun,
  DecisionResponse,
  ErrorBody,
  Health,
  Metrics,
  MessageRequest,
  Reply,
  RunsList,
} from "./types";

export interface ClientOptions {
  baseUrl?: string;
  timeoutMs?: number;
  fetchFn?: typeof fetch;
}

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);
const isArr = (v: unknown): v is unknown[] => Array.isArray(v);
const isStr = (v: unknown): v is string => typeof v === "string";
const isInt = (v: unknown): v is number => typeof v === "number" && Number.isSafeInteger(v);

const READINESS = ["READY", "NOT_READY", "ERROR", "UNSUPPORTED"];
const SIMULATION = ["SUCCESS", "NO_SCENARIOS", "STALE_CONTEXT", "ERROR"];

function validScenario(v: unknown): boolean {
  return (
    isObj(v) &&
    isStr(v.label) &&
    isInt(v.term_months) &&
    isInt(v.charges_cents) &&
    isInt(v.total_cents) &&
    isInt(v.installment_cents) &&
    typeof v.fits_capacity === "boolean"
  );
}

/** Structural guard of the fields the screen reads; the Python tests check the full contract. */
export function isDecisionResponse(v: unknown): v is DecisionResponse {
  if (!isObj(v) || !isStr(v.session_id) || !isInt(v.context_version)) return false;
  const r = v.readiness;
  if (!isObj(r) || !isStr(r.status) || !READINESS.includes(r.status)) return false;
  if (!isArr(r.rules) || !isArr(r.blockers) || !isArr(r.errors)) return false;
  if (!isArr(v.investigation_topics) || !isArr(v.pending_blockers) || !isArr(v.errors)) {
    return false;
  }
  const e = v.evidence;
  if (!isObj(e) || !isArr(e.facts) || !isArr(e.hypotheses) || !isArr(e.conflicts)) return false;
  const s = v.simulation;
  if (s !== null && s !== undefined) {
    if (!isObj(s) || !isStr(s.status) || !SIMULATION.includes(s.status) || !isArr(s.scenarios)) {
      return false;
    }
    if (!s.scenarios.every(validScenario)) return false;
  }
  return true;
}

function isErrorBody(v: unknown): v is ErrorBody {
  return isObj(v) && isStr(v.error_code);
}

export function createClient(options: ClientOptions = {}) {
  const baseUrl = (options.baseUrl ?? API_BASE_URL).replace(/\/+$/, "");
  const timeoutMs = options.timeoutMs ?? REQUEST_TIMEOUT_MS;
  const fetchFn = options.fetchFn ?? ((...args: Parameters<typeof fetch>) => fetch(...args));

  async function call(
    path: string,
    init: { method: "GET" | "POST"; managerId?: string; traceId?: string; body?: unknown },
  ): Promise<{ response: Response; body: unknown }> {
    const headers: Record<string, string> = {};
    if (init.managerId !== undefined) headers["X-Manager-Id"] = init.managerId;
    if (init.traceId !== undefined) headers["X-Trace-Id"] = init.traceId;
    if (init.body !== undefined) headers["Content-Type"] = "application/json";
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    let response: Response;
    try {
      response = await fetchFn(`${baseUrl}${path}`, {
        method: init.method,
        headers,
        body: init.body === undefined ? undefined : JSON.stringify(init.body),
        signal: controller.signal,
      });
    } catch (error) {
      const aborted = controller.signal.aborted || (error as Error)?.name === "AbortError";
      throw new ApiError(aborted ? "timeout" : "network", aborted ? "TIMEOUT" : "NETWORK", null, null);
    } finally {
      clearTimeout(timer);
    }
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    if (!response.ok) {
      const traceId = isErrorBody(body) && isStr(body.trace_id)
        ? body.trace_id
        : response.headers.get("X-Trace-Id");
      const code = isErrorBody(body) ? body.error_code : "INTERNAL";
      throw new ApiError("http", code, response.status, traceId);
    }
    return { response, body };
  }

  return {
    /** POST /messages. Never retried: the endpoint is not idempotent (optimistic lock, ADR-003). */
    async postMessage(managerId: string, request: MessageRequest, traceId?: string): Promise<Reply> {
      const { response, body } = await call("/messages", {
        method: "POST", managerId, traceId, body: request,
      });
      if (!isDecisionResponse(body)) {
        throw new ApiError("shape", "BAD_SHAPE", response.status, response.headers.get("X-Trace-Id"));
      }
      return { decision: body, traceId: response.headers.get("X-Trace-Id") ?? "" };
    },

    async getRun(managerId: string, traceId: string): Promise<DebugRun> {
      const { body } = await call(`/debug/runs/${encodeURIComponent(traceId)}`, {
        method: "GET", managerId,
      });
      if (!isObj(body) || !isArr(body.events)) throw new ApiError("shape", "BAD_SHAPE", null, null);
      return body as unknown as DebugRun;
    },

    async listRuns(managerId: string, sessionId: string): Promise<RunsList> {
      const { body } = await call(`/debug/runs?session_id=${encodeURIComponent(sessionId)}`, {
        method: "GET", managerId,
      });
      if (!isObj(body) || !isArr(body.runs)) throw new ApiError("shape", "BAD_SHAPE", null, null);
      return body as unknown as RunsList;
    },

    async getMetrics(managerId: string): Promise<Metrics> {
      const { body } = await call("/debug/metrics", { method: "GET", managerId });
      if (!isObj(body)) throw new ApiError("shape", "BAD_SHAPE", null, null);
      return body;
    },

    async getHealth(): Promise<Health> {
      const { body } = await call("/healthz", { method: "GET" });
      if (!isObj(body) || !isStr(body.status)) throw new ApiError("shape", "BAD_SHAPE", null, null);
      return body as unknown as Health;
    },
  };
}

export type ApiClient = ReturnType<typeof createClient>;
export const api: ApiClient = createClient();
