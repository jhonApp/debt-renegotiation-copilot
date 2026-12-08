import { describe, expect, it } from "vitest";
import { ApiError } from "../api/errors";
import type { DecisionResponse } from "../api/types";
import scenario1 from "../test/fixtures/scenario1_ready.json";
import { initialState, latestRun, reducer, type State } from "./reducer";

const decision = scenario1.body as unknown as DecisionResponse;
const base = (): State =>
  initialState({ managerId: "mgr-001", customerId: "cus-001", sessionId: "s-1", debug: false });

describe("reducer", () => {
  it("a reply replaces the panels and appends the run", () => {
    let state = reducer(base(), { type: "send_start", message: "oi" });
    expect(state.pending).toBe(true);
    expect(state.messages.map((m) => m.text)).toEqual(["oi"]);
    state = reducer(state, { type: "send_ok", message: "oi", traceId: "t-1", decision });
    expect(state.pending).toBe(false);
    expect(latestRun(state)?.traceId).toBe("t-1");
    state = reducer(state, { type: "send_start", message: "de novo" });
    state = reducer(state, { type: "send_ok", message: "de novo", traceId: "t-2", decision });
    expect(state.runs.map((r) => r.traceId)).toEqual(["t-1", "t-2"]);
    expect(latestRun(state)?.traceId).toBe("t-2");
  });

  it("new conversation clears state", () => {
    let state = reducer(base(), { type: "send_start", message: "oi" });
    state = reducer(state, { type: "send_ok", message: "oi", traceId: "t-1", decision });
    state = reducer(state, { type: "register_decision", at: "2026-01-01T00:00:00Z", scenarioLabel: null, note: "x" });
    state = reducer(state, { type: "set_draft", draft: "rascunho" });
    state = reducer(state, { type: "new_session", sessionId: "s-2" });
    expect(state.sessionId).toBe("s-2");
    expect(state.runs).toEqual([]);
    expect(state.messages).toEqual([]);
    expect(state.decisions).toEqual([]);
    expect(state.draft).toBe("");
    expect(state.managerId).toBe("mgr-001");
  });

  it("changing manager or customer starts a new session", () => {
    let state = reducer(base(), { type: "send_start", message: "oi" });
    state = reducer(state, { type: "set_customer", customerId: "cus-002", sessionId: "s-2" });
    expect(state).toMatchObject({ customerId: "cus-002", sessionId: "s-2", messages: [], runs: [] });
    state = reducer(state, { type: "set_manager", managerId: "mgr-002", sessionId: "s-3" });
    expect(state).toMatchObject({ managerId: "mgr-002", sessionId: "s-3" });
  });

  it("an access error leaves no data and keeps the message for a retry", () => {
    let state = reducer(base(), { type: "send_start", message: "oi" });
    state = reducer(state, { type: "send_ok", message: "oi", traceId: "t-1", decision });
    state = reducer(state, { type: "send_start", message: "outra" });
    state = reducer(state, {
      type: "send_fail",
      error: new ApiError("http", "NOT_AUTHORIZED", 403, "t-9"),
      message: "outra",
    });
    expect(state.runs).toEqual([]);
    expect(state.error?.message).toBe("outra");
    expect(state.pending).toBe(false);
  });

  it("a non-access error keeps the previous run", () => {
    let state = reducer(base(), { type: "send_start", message: "oi" });
    state = reducer(state, { type: "send_ok", message: "oi", traceId: "t-1", decision });
    state = reducer(state, {
      type: "send_fail",
      error: new ApiError("network", "NETWORK", null, null),
      message: "x",
    });
    expect(state.runs).toHaveLength(1);
  });
});
