import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  type ReactNode,
} from "react";
import { api as defaultApi, type ApiClient } from "../api/client";
import { ApiError } from "../api/errors";
import { DEFAULT_CUSTOMER, DEFAULT_MANAGER, MANAGER_ID_PATTERN } from "../config/demo";
import { MAX_MESSAGE_LENGTH, MAX_NOTE_LENGTH } from "../config/env";
import { initialState, reducer, type State } from "./reducer";
import {
  KEYS,
  newSessionId,
  readDebug,
  readSession,
  writeDebug,
  writeSession,
} from "./storage";

export interface SessionActions {
  send: (message: string, retry?: boolean) => Promise<void>;
  retry: () => Promise<void>;
  setManager: (managerId: string) => boolean;
  setCustomer: (customerId: string) => void;
  newConversation: () => void;
  setDraft: (draft: string) => void;
  registerDecision: (scenarioLabel: string | null, note: string) => void;
  setDebug: (on: boolean) => void;
  dismissError: () => void;
}

interface Ctx {
  state: State;
  actions: SessionActions;
  client: ApiClient;
}

const SessionCtx = createContext<Ctx | null>(null);

export function SessionProvider({
  children,
  client = defaultApi,
}: {
  children: ReactNode;
  client?: ApiClient;
}) {
  const [state, dispatch] = useReducer(reducer, undefined, () => {
    const manager = readSession(KEYS.manager);
    return initialState({
      managerId: manager && MANAGER_ID_PATTERN.test(manager) ? manager : DEFAULT_MANAGER,
      customerId: readSession(KEYS.customer) ?? DEFAULT_CUSTOMER,
      sessionId: newSessionId(), // a reload starts a new session
      debug: readDebug(),
    });
  });
  const live = useRef(state);
  live.current = state;
  const inFlight = useRef(false);

  useEffect(() => {
    writeSession(KEYS.manager, state.managerId);
    writeSession(KEYS.customer, state.customerId);
    writeSession(KEYS.session, state.sessionId);
  }, [state.managerId, state.customerId, state.sessionId]);

  const send = useCallback(
    async (message: string, retry = false) => {
      const text = message.trim();
      if (inFlight.current || text.length < 1 || text.length > MAX_MESSAGE_LENGTH) return;
      inFlight.current = true;
      const { managerId, customerId, sessionId } = live.current;
      dispatch({ type: "send_start", message: text, retry });
      try {
        const reply = await client.postMessage(managerId, {
          schema_version: "1",
          session_id: sessionId,
          customer_id: customerId,
          message: text,
        });
        if (live.current.sessionId !== sessionId) return; // identity changed while waiting
        dispatch({ type: "send_ok", message: text, traceId: reply.traceId, decision: reply.decision });
      } catch (error) {
        if (live.current.sessionId !== sessionId) return;
        const apiError =
          error instanceof ApiError ? error : new ApiError("network", "NETWORK", null, null);
        // Only the error code reaches the console, never the message text.
        console.error(`api error: ${apiError.code}`);
        dispatch({ type: "send_fail", error: apiError, message: text });
      } finally {
        inFlight.current = false;
      }
    },
    [client],
  );

  const actions = useMemo<SessionActions>(
    () => ({
      send,
      retry: async () => {
        const failed = live.current.error;
        if (failed) await send(failed.message, true);
      },
      setManager: (managerId) => {
        if (!MANAGER_ID_PATTERN.test(managerId)) return false;
        dispatch({ type: "set_manager", managerId, sessionId: newSessionId() });
        return true;
      },
      setCustomer: (customerId) =>
        dispatch({ type: "set_customer", customerId, sessionId: newSessionId() }),
      newConversation: () => dispatch({ type: "new_session", sessionId: newSessionId() }),
      setDraft: (draft) => dispatch({ type: "set_draft", draft }),
      registerDecision: (scenarioLabel, note) =>
        dispatch({
          type: "register_decision",
          at: new Date().toISOString(),
          scenarioLabel,
          note: note.slice(0, MAX_NOTE_LENGTH),
        }),
      setDebug: (on) => {
        writeDebug(on);
        dispatch({ type: "set_debug", on });
      },
      dismissError: () => dispatch({ type: "dismiss_error" }),
    }),
    [send],
  );

  const value = useMemo(() => ({ state, actions, client }), [state, actions, client]);
  return <SessionCtx.Provider value={value}>{children}</SessionCtx.Provider>;
}

export function useSession(): Ctx {
  const ctx = useContext(SessionCtx);
  if (!ctx) throw new Error("useSession must be used inside SessionProvider");
  return ctx;
}
