import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactElement } from "react";
import { vi } from "vitest";
import type { ApiClient } from "../api/client";
import { ApiError } from "../api/errors";
import type { DecisionResponse, Health } from "../api/types";
import { SessionProvider } from "../state/SessionContext";

type Fixture = { status: number; trace_id_header: string | null; body: unknown };
const files = import.meta.glob("./fixtures/*.json", { import: "default", eager: true }) as Record<
  string,
  Fixture
>;

export function fixture(name: string): Fixture {
  const entry = Object.entries(files).find(([path]) => path.endsWith(`/${name}.json`));
  if (!entry) throw new Error(`missing fixture ${name}`);
  return entry[1];
}

export function decision(name: string): DecisionResponse {
  return structuredClone(fixture(name).body) as DecisionResponse;
}

export const HEALTH_OK: Health = {
  status: "ok",
  service: "api",
  version: "0.0.0",
  llm_configured: true,
  knowledge: "ready",
};

export function fakeClient(overrides: Partial<ApiClient> = {}): ApiClient {
  return {
    postMessage: vi.fn(async () => ({ decision: decision("scenario1_ready"), traceId: "trace-1" })),
    getRun: vi.fn(async () => structuredClone(fixture("debug_run").body) as never),
    listRuns: vi.fn(async () => structuredClone(fixture("debug_runs").body) as never),
    getMetrics: vi.fn(async () => structuredClone(fixture("debug_metrics").body) as never),
    getHealth: vi.fn(async () => HEALTH_OK),
    ...overrides,
  };
}

export function replyWith(d: DecisionResponse, traceId = "trace-1") {
  return vi.fn(async () => ({ decision: d, traceId }));
}

export function failWith(code: string, status: number | null, traceId: string | null = "trace-err") {
  return vi.fn(async () => {
    throw new ApiError(status === null ? "network" : "http", code, status, traceId);
  });
}

export function renderWithSession(ui: ReactElement, client: ApiClient = fakeClient()) {
  const user = userEvent.setup();
  const view = render(<SessionProvider client={client}>{ui}</SessionProvider>);
  return { user, client, ...view };
}

/** Types a message and presses the send button. */
export async function sendMessage(
  user: ReturnType<typeof userEvent.setup>,
  screen: typeof import("@testing-library/react").screen,
  text: string,
) {
  const input = screen.getByLabelText("Mensagem");
  await user.clear(input);
  await user.click(input);
  await user.paste(text);
  await user.click(screen.getByRole("button", { name: "Enviar" }));
}
