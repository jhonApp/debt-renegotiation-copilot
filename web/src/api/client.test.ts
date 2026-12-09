import { afterEach, describe, expect, it, vi } from "vitest";
import { createClient, isDecisionResponse } from "./client";
import { ApiError } from "./errors";
import type { MessageRequest } from "./types";

const fixtureFiles = import.meta.glob("../test/fixtures/*.json", {
  import: "default",
  eager: true,
}) as Record<string, { status: number; trace_id_header: string | null; body: unknown }>;

const REQUEST: MessageRequest = {
  schema_version: "1",
  session_id: "5b2f4a1e-7a3c-4f0d-9e1b-3c2a1d4e5f60",
  customer_id: "cus-001",
  message: "texto sigiloso do cliente",
};

function fixture(name: string) {
  const entry = Object.entries(fixtureFiles).find(([path]) => path.endsWith(`/${name}.json`));
  if (!entry) throw new Error(`missing fixture ${name}`);
  return entry[1];
}

function reply(status: number, body: unknown, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("client", () => {
  it("sends X-Manager-Id on every request", async () => {
    const fetchFn = vi.fn(async () => reply(200, fixture("health_ok").body)) as unknown as typeof fetch;
    const client = createClient({ baseUrl: "http://api.test", fetchFn });
    const ok = fixture("scenario1_ready");
    (fetchFn as unknown as ReturnType<typeof vi.fn>).mockImplementation(async (url: string) => {
      if (url.endsWith("/messages")) return reply(200, ok.body, { "X-Trace-Id": "abc" });
      if (url.includes("/debug/runs/")) return reply(200, fixture("debug_run").body);
      if (url.includes("/debug/runs")) return reply(200, fixture("debug_runs").body);
      return reply(200, fixture("debug_metrics").body);
    });
    await client.postMessage("mgr-001", REQUEST);
    await client.getRun("mgr-001", "abc");
    await client.listRuns("mgr-001", REQUEST.session_id);
    await client.getMetrics("mgr-001");
    const calls = (fetchFn as unknown as ReturnType<typeof vi.fn>).mock.calls as [string, RequestInit][];
    expect(calls).toHaveLength(4);
    for (const [, init] of calls) {
      expect((init.headers as Record<string, string>)["X-Manager-Id"]).toBe("mgr-001");
    }
    expect(calls[0][0]).toBe("http://api.test/messages");
  });

  it("keeps the X-Trace-Id of the reply", async () => {
    const fetchFn = vi.fn(async () =>
      reply(200, fixture("scenario1_ready").body, { "X-Trace-Id": "trace-9" }),
    ) as unknown as typeof fetch;
    const result = await createClient({ fetchFn }).postMessage("mgr-001", REQUEST);
    expect(result.traceId).toBe("trace-9");
    expect(result.decision.readiness.status).toBe("READY");
  });

  it("accepts every recorded fixture", () => {
    const decisions = Object.entries(fixtureFiles).filter(
      ([path, f]) => path.includes("scenario") && f.status === 200,
    );
    expect(decisions.length).toBe(6);
    for (const [path, f] of decisions) expect(isDecisionResponse(f.body), path).toBe(true);
  });

  it("maps recorded error bodies to typed errors with the trace id", async () => {
    const f = fixture("scenario7_forbidden");
    const fetchFn = vi.fn(async () => reply(f.status, f.body)) as unknown as typeof fetch;
    const error = await createClient({ fetchFn })
      .postMessage("mgr-002", REQUEST)
      .catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).code).toBe("NOT_AUTHORIZED");
    expect((error as ApiError).status).toBe(403);
    expect((error as ApiError).traceId).toBe((f.body as { trace_id: string }).trace_id);
  });

  it("invalid shape is rejected", async () => {
    const fetchFn = vi.fn(async () => reply(200, { hello: "world" })) as unknown as typeof fetch;
    const error = await createClient({ fetchFn })
      .postMessage("mgr-001", REQUEST)
      .catch((e: unknown) => e);
    expect((error as ApiError).kind).toBe("shape");
    const missingScenarioField = structuredClone(fixture("scenario1_ready").body) as {
      simulation: { scenarios: Record<string, unknown>[] };
    };
    delete missingScenarioField.simulation.scenarios[0].installment_cents;
    expect(isDecisionResponse(missingScenarioField)).toBe(false);
  });

  it("network failure is a typed error", async () => {
    const fetchFn = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    }) as unknown as typeof fetch;
    const error = await createClient({ fetchFn })
      .postMessage("mgr-001", REQUEST)
      .catch((e: unknown) => e);
    expect((error as ApiError).kind).toBe("network");
  });

  it("times out after 60 seconds", async () => {
    vi.useFakeTimers();
    const fetchFn = vi.fn(
      (_url: string, init: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init.signal?.addEventListener("abort", () =>
            reject(new DOMException("aborted", "AbortError")),
          );
        }),
    ) as unknown as typeof fetch;
    const pending = createClient({ fetchFn }).postMessage("mgr-001", REQUEST).catch((e: unknown) => e);
    await vi.advanceTimersByTimeAsync(59_999);
    let settled = false;
    void pending.then(() => (settled = true));
    await Promise.resolve();
    expect(settled).toBe(false);
    await vi.advanceTimersByTimeAsync(2);
    const error = await pending;
    expect((error as ApiError).kind).toBe("timeout");
  });

  it("never retries a post", async () => {
    const fetchFn = vi.fn(async () =>
      reply(503, fixture("error_db_unavailable").body),
    ) as unknown as typeof fetch;
    const error = await createClient({ fetchFn })
      .postMessage("mgr-001", REQUEST)
      .catch((e: unknown) => e);
    expect((error as ApiError).code).toBe("DB_UNAVAILABLE");
    expect(fetchFn).toHaveBeenCalledTimes(1);
  });

  it("never logs the message", async () => {
    const spies = [
      vi.spyOn(console, "log"),
      vi.spyOn(console, "error"),
      vi.spyOn(console, "warn"),
      vi.spyOn(console, "info"),
    ];
    const fetchFn = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    }) as unknown as typeof fetch;
    await createClient({ fetchFn }).postMessage("mgr-001", REQUEST).catch(() => undefined);
    for (const spy of spies) expect(spy).not.toHaveBeenCalled();
  });

  it("reads /healthz and maps a 503", async () => {
    const ok = createClient({ fetchFn: vi.fn(async () => reply(200, fixture("health_ok").body)) as unknown as typeof fetch });
    expect((await ok.getHealth()).knowledge).toBeTruthy();
    const down = createClient({
      fetchFn: vi.fn(async () =>
        reply(503, { status: "degraded", service: "api", error_code: "DB_UNAVAILABLE" }),
      ) as unknown as typeof fetch,
    });
    const error = await down.getHealth().catch((e: unknown) => e);
    expect((error as ApiError).code).toBe("DB_UNAVAILABLE");
  });
});
