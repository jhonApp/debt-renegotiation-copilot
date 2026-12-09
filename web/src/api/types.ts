// Hand-written mirror of api/app/contracts (RF-09). Money is integer cents (ADR-007).
// Drift is caught by api/tests/contracts/test_web_fixtures.py, which validates the fixtures
// with the real Pydantic models.

export type ReadinessStatus = "READY" | "NOT_READY" | "ERROR" | "UNSUPPORTED";
export type Resolution = "ASK_CUSTOMER" | "REFRESH_SYSTEM" | "HUMAN_REVIEW";
export type BlockerType = "MISSING_FIELD" | "STALE_DATA" | "CONTRADICTION" | "UNKNOWN";
export type RuleResult = "PASS" | "BLOCK" | "SKIPPED";
export type SimulationStatus = "SUCCESS" | "NO_SCENARIOS" | "STALE_CONTEXT" | "ERROR";

export interface MessageRequest {
  schema_version: "1";
  session_id: string;
  customer_id: string;
  message: string;
}

export interface RuleOutcome {
  rule_id: string;
  result: RuleResult;
}

export interface Blocker {
  rule_id: string | null;
  field: string;
  type: BlockerType;
  resolution: Resolution;
  detail?: string | null;
}

export interface ReadinessErrorEntry {
  rule_id: string;
  code: string;
  message: string;
}

export interface Readiness {
  schema_version: "1";
  status: ReadinessStatus;
  context_version: number;
  resolved_contract_id: string | null;
  rules: RuleOutcome[];
  blockers: Blocker[];
  errors: ReadinessErrorEntry[];
}

export interface InvestigationTopic {
  code: string;
  title: string;
  description: string;
  question: string;
  blocker_refs: string[];
}

export interface Scenario {
  condition_id: string;
  label: string;
  term_months: number;
  charges_cents: number;
  total_cents: number;
  installment_cents: number;
  fits_capacity: boolean;
}

export interface SimulationErrorEntry {
  code: string;
  message: string;
}

export interface Simulation {
  schema_version: "1";
  status: SimulationStatus;
  context_version: number;
  contract_id: string;
  objective: string;
  conditions_version: string;
  current_conditions_version: string | null;
  balance_cents: number;
  monthly_capacity_cents: number;
  scenarios: Scenario[];
  errors: SimulationErrorEntry[];
}

export type FactValue = string | number | boolean | null;

export interface Fact {
  field: string;
  value: FactValue;
  source: string;
  as_of?: string | null;
  ref?: string | null;
  confirmed: boolean;
}

export interface Hypothesis {
  statement: string;
  evidence_refs: string[];
}

export interface Conflict {
  field: string;
  sources: string[];
  blocking: boolean;
}

export interface Evidence {
  facts: Fact[];
  hypotheses: Hypothesis[];
  conflicts: Conflict[];
}

export interface ResponseError {
  code: string;
  message: string;
}

export interface DecisionResponse {
  schema_version: "1";
  session_id: string;
  context_version: number;
  readiness: Readiness;
  investigation_topics: InvestigationTopic[];
  pending_blockers: Blocker[];
  simulation: Simulation | null;
  evidence: Evidence;
  errors: ResponseError[];
}

export interface ErrorBody {
  error_code: string;
  message: string;
  trace_id: string;
}

export interface DebugEvent {
  ts: string;
  trace_id: string;
  event: string;
  step: string;
  status: string;
  component: string;
  duration_ms: number | null;
  error_code: string | null;
  data?: Record<string, unknown>;
}

export interface DebugRun {
  trace_id: string;
  events: DebugEvent[];
}

export interface RunSummary {
  trace_id: string;
  event_count: number;
  status: string;
  readiness_status: string | null;
}

export interface RunsList {
  session_id: string;
  runs: RunSummary[];
}

export type Metrics = Record<string, unknown>;

export interface Health {
  status: string;
  service?: string;
  version?: string;
  llm_configured?: boolean;
  knowledge?: string;
  error_code?: string;
}

/** A message reply with the trace id the API returned in `X-Trace-Id`. */
export interface Reply {
  decision: DecisionResponse;
  traceId: string;
}
