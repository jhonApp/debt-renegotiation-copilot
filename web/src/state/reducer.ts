import type { ApiError } from "../api/errors";
import type { DecisionResponse } from "../api/types";

export interface ChatMessage {
  id: number;
  text: string;
}

export interface RunEntry {
  id: number;
  messageId: number;
  traceId: string;
  message: string;
  decision: DecisionResponse;
}

export interface ManagerDecision {
  id: number;
  at: string; // ISO time of registration
  scenarioLabel: string | null; // null: "Nenhum"
  note: string;
}

export interface State {
  managerId: string;
  customerId: string;
  sessionId: string;
  draft: string;
  messages: ChatMessage[];
  runs: RunEntry[];
  pending: boolean;
  error: { error: ApiError; message: string } | null;
  decisions: ManagerDecision[];
  debug: boolean;
  nextId: number;
}

export type Action =
  | { type: "send_start"; message: string; retry?: boolean }
  | { type: "send_ok"; message: string; traceId: string; decision: DecisionResponse }
  | { type: "send_fail"; error: ApiError; message: string }
  | { type: "set_manager"; managerId: string; sessionId: string }
  | { type: "set_customer"; customerId: string; sessionId: string }
  | { type: "new_session"; sessionId: string }
  | { type: "set_draft"; draft: string }
  | { type: "register_decision"; at: string; scenarioLabel: string | null; note: string }
  | { type: "set_debug"; on: boolean }
  | { type: "dismiss_error" };

export function initialState(init: {
  managerId: string;
  customerId: string;
  sessionId: string;
  debug: boolean;
}): State {
  return {
    ...init,
    draft: "",
    messages: [],
    runs: [],
    pending: false,
    error: null,
    decisions: [],
    nextId: 1,
  };
}

/** The conversation parts that belong to one session; identity changes start from here. */
function fresh(state: State, patch: Partial<State>): State {
  return {
    ...state,
    draft: "",
    messages: [],
    runs: [],
    pending: false,
    error: null,
    decisions: [],
    nextId: 1,
    ...patch,
  };
}

export function reducer(state: State, action: Action): State {
  switch (action.type) {
    case "send_start":
      return {
        ...state,
        pending: true,
        error: null,
        draft: action.retry ? state.draft : "",
        // A retry resends the same message: it is not echoed twice.
        messages: action.retry
          ? state.messages
          : [...state.messages, { id: state.nextId, text: action.message }],
        nextId: action.retry ? state.nextId : state.nextId + 1,
      };
    case "send_ok":
      return {
        ...state,
        pending: false,
        error: null,
        runs: [
          ...state.runs,
          {
            id: state.nextId,
            messageId: state.messages[state.messages.length - 1]?.id ?? 0,
            traceId: action.traceId,
            message: action.message,
            decision: action.decision,
          },
        ],
        nextId: state.nextId + 1,
      };
    case "send_fail": {
      // Access errors must leave no customer data on screen.
      const denied = action.error.status === 401 || action.error.status === 403;
      return {
        ...state,
        pending: false,
        error: { error: action.error, message: action.message },
        runs: denied ? [] : state.runs,
      };
    }
    case "set_manager":
      return fresh(state, { managerId: action.managerId, sessionId: action.sessionId });
    case "set_customer":
      return fresh(state, { customerId: action.customerId, sessionId: action.sessionId });
    case "new_session":
      return fresh(state, { sessionId: action.sessionId });
    case "set_draft":
      return { ...state, draft: action.draft };
    case "register_decision":
      return {
        ...state,
        decisions: [
          ...state.decisions,
          { id: state.nextId, at: action.at, scenarioLabel: action.scenarioLabel, note: action.note },
        ],
        nextId: state.nextId + 1,
      };
    case "set_debug":
      return { ...state, debug: action.on };
    case "dismiss_error":
      return { ...state, error: null };
  }
}

export function latestRun(state: State): RunEntry | null {
  return state.runs.length > 0 ? state.runs[state.runs.length - 1] : null;
}
