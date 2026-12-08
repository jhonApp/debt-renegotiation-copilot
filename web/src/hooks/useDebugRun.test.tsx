import { renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { fakeClient } from "../test/utils";
import { useDebugRun } from "./useDebugRun";

describe("useDebugRun", () => {
  it("no request while the toggle is off", async () => {
    const client = fakeClient();
    const { result } = renderHook(() => useDebugRun(client, false, "mgr-001", "s", "trace"));
    await new Promise((r) => setTimeout(r, 30));
    expect(result.current.run).toBeNull();
    expect(client.getRun).not.toHaveBeenCalled();
    expect(client.listRuns).not.toHaveBeenCalled();
    expect(client.getMetrics).not.toHaveBeenCalled();
  });

  it("loads the run, the list and the metrics when on, and stops when turned off", async () => {
    const client = fakeClient();
    const { result, rerender } = renderHook(
      ({ on }) => useDebugRun(client, on, "mgr-001", "s", "trace"),
      { initialProps: { on: true } },
    );
    await waitFor(() => expect(result.current.run).not.toBeNull());
    expect(result.current.runs).not.toBeNull();
    expect(result.current.metrics).not.toBeNull();
    rerender({ on: false });
    await waitFor(() => expect(result.current.run).toBeNull());
    expect(client.getRun).toHaveBeenCalledTimes(1);
  });

  it("no request before the first reply", async () => {
    const client = fakeClient();
    renderHook(() => useDebugRun(client, true, "mgr-001", "s", null));
    await new Promise((r) => setTimeout(r, 30));
    expect(client.getRun).not.toHaveBeenCalled();
  });
});
