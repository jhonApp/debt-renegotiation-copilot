import { renderHook, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ApiError } from "../api/errors";
import { fakeClient, HEALTH_OK } from "../test/utils";
import { useHealth } from "./useHealth";

describe("useHealth", () => {
  it("maps health fields to messages", async () => {
    const client = fakeClient({
      getHealth: vi.fn(async () => ({ ...HEALTH_OK, llm_configured: false, knowledge: "warming" })),
    });
    const { result } = renderHook(() => useHealth(client));
    await waitFor(() => expect(result.current.state).toBe("ok"));
    expect(result.current.messages).toContain("API disponível");
    expect(result.current.messages).toContain("Base de conhecimento carregando");
    expect(result.current.messages.join(" ")).toContain("Modelo de linguagem não configurado");
    expect(client.getHealth).toHaveBeenCalledTimes(1);
  });

  it("maps a failed knowledge base", async () => {
    const client = fakeClient({ getHealth: async () => ({ ...HEALTH_OK, knowledge: "failed" }) });
    const { result } = renderHook(() => useHealth(client));
    await waitFor(() => expect(result.current.state).toBe("ok"));
    expect(result.current.messages).toContain("Base de conhecimento indisponível");
  });

  it("unreachable api", async () => {
    const client = fakeClient({
      getHealth: async () => {
        throw new ApiError("network", "NETWORK", null, null);
      },
    });
    const { result } = renderHook(() => useHealth(client));
    await waitFor(() => expect(result.current.state).toBe("api_down"));
    expect(result.current.messages).toEqual(["API indisponível"]);
  });

  it("database down", async () => {
    const client = fakeClient({
      getHealth: async () => {
        throw new ApiError("http", "DB_UNAVAILABLE", 503, null);
      },
    });
    const { result } = renderHook(() => useHealth(client));
    await waitFor(() => expect(result.current.state).toBe("db_down"));
    expect(result.current.messages).toEqual(["Banco indisponível"]);
  });
});
