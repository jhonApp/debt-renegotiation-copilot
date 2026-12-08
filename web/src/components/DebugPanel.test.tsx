import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { ApiError } from "../api/errors";
import type { DebugRun } from "../api/types";
import { DEBUG_DISABLED } from "../copy/pt-BR";
import { fakeClient, fixture, renderWithSession, sendMessage } from "../test/utils";

const recorded = () => structuredClone(fixture("debug_run").body) as DebugRun;

describe("DebugPanel", () => {
  it("off by default", async () => {
    const client = fakeClient();
    const { user } = renderWithSession(<App />, client);
    const panel = within(screen.getByTestId("debug"));
    expect(panel.getByLabelText("Depuração")).not.toBeChecked();
    expect(panel.getByText("A depuração está desligada.")).toBeInTheDocument();
    await sendMessage(user, screen, "oi");
    await screen.findByTestId("readiness-status");
    expect(client.getRun).not.toHaveBeenCalled();
    expect(client.listRuns).not.toHaveBeenCalled();
    expect(client.getMetrics).not.toHaveBeenCalled();
    expect(panel.queryByTestId("timeline")).not.toBeInTheDocument();
  });

  it("renders the timeline and highlights errors", async () => {
    const run = recorded();
    run.events[2] = { ...run.events[2], status: "error", error_code: "MCP_TIMEOUT", duration_ms: 1 };
    run.events[3] = { ...run.events[3], status: "retry" };
    run.events[4] = { ...run.events[4], duration_ms: 987654 };
    const client = fakeClient({ getRun: vi.fn(async () => run) });
    const { user } = renderWithSession(<App />, client);
    await sendMessage(user, screen, "oi");
    await screen.findByTestId("readiness-status");
    const panel = within(screen.getByTestId("debug"));
    await user.click(panel.getByLabelText("Depuração"));
    const timeline = await panel.findByTestId("timeline");
    expect(client.getRun).toHaveBeenCalledWith("mgr-001", "trace-1");
    const rows = within(timeline).getAllByTestId("event-row");
    expect(rows).toHaveLength(run.events.length);
    expect(rows[2]).toHaveClass("status-error");
    expect(rows[2]).toHaveTextContent("MCP_TIMEOUT");
    expect(rows[2]).toHaveTextContent("(erro)");
    expect(rows[3]).toHaveClass("status-retry");
    expect(rows[4]).toHaveClass("slowest");
    expect(rows[4]).toHaveTextContent("mais lento");
    expect(within(timeline).getAllByText(/mais lento/)).toHaveLength(1);
    expect(window.localStorage.getItem("mw.debug")).toBe("true");
  });

  it("runs tab and metrics summary load", async () => {
    const { user } = renderWithSession(<App />);
    await sendMessage(user, screen, "oi");
    await screen.findByTestId("readiness-status");
    const panel = within(screen.getByTestId("debug"));
    await user.click(panel.getByLabelText("Depuração"));
    await panel.findByTestId("timeline");
    await user.click(panel.getByRole("tab", { name: "Execuções" }));
    expect(within(await panel.findByTestId("runs")).getAllByRole("row").length).toBeGreaterThan(1);
    await user.click(panel.getByRole("tab", { name: "Métricas" }));
    const metrics = await panel.findByTestId("metrics");
    expect(metrics).toHaveTextContent("runs");
    expect(metrics).toHaveTextContent("step_latency");
  });

  it("404 shows disabled message and keeps the app working", async () => {
    const notFound = vi.fn(async () => {
      throw new ApiError("http", "NOT_FOUND", 404, "t");
    });
    const client = fakeClient({ getRun: notFound as never });
    const { user } = renderWithSession(<App />, client);
    await sendMessage(user, screen, "oi");
    await screen.findByTestId("readiness-status");
    const panel = within(screen.getByTestId("debug"));
    await user.click(panel.getByLabelText("Depuração"));
    expect(await panel.findByText(DEBUG_DISABLED)).toBeInTheDocument();
    expect(panel.queryByTestId("timeline")).not.toBeInTheDocument();
    // the main flow still works
    await sendMessage(user, screen, "outra");
    await waitFor(() => expect(client.postMessage).toHaveBeenCalledTimes(2));
    expect(screen.queryByTestId("error-banner")).not.toBeInTheDocument();
  });

  it("renders event data as text", async () => {
    const run = recorded();
    const markup = '<img src=x onerror="window.__pwned=1">';
    run.events[1] = { ...run.events[1], data: { note: markup, nested: { a: 1 } } };
    const { user } = renderWithSession(<App />, fakeClient({ getRun: vi.fn(async () => run) }));
    await sendMessage(user, screen, "oi");
    await screen.findByTestId("readiness-status");
    const panel = within(screen.getByTestId("debug"));
    await user.click(panel.getByLabelText("Depuração"));
    const timeline = await panel.findByTestId("timeline");
    expect(timeline).toHaveTextContent(`note=${markup}`);
    expect(timeline).toHaveTextContent("nested=...");
    expect(document.querySelector("img")).toBeNull();
    expect((window as unknown as { __pwned?: number }).__pwned).toBeUndefined();
  });
});
