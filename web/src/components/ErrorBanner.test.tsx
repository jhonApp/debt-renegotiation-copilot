import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { ApiError } from "../api/errors";
import { decision, failWith, fakeClient, fixture, renderWithSession, sendMessage } from "../test/utils";

describe("ErrorBanner", () => {
  it("shows copy and trace id and renders no data", async () => {
    const f = fixture("scenario7_forbidden");
    const traceId = (f.body as { trace_id: string }).trace_id;
    const client = fakeClient({ postMessage: failWith("NOT_AUTHORIZED", 403, traceId) as never });
    const { user } = renderWithSession(<App />, client);
    await sendMessage(user, screen, "oi");
    const banner = await screen.findByTestId("error-banner");
    expect(banner).toHaveTextContent("Este gerente não tem acesso a este cliente.");
    expect(banner).toHaveTextContent(traceId);
    expect(banner).not.toHaveTextContent("not authorized"); // never the server text
    expect(screen.queryByTestId("readiness-status")).not.toBeInTheDocument();
    expect(screen.queryAllByTestId("scenario")).toHaveLength(0);
    expect(screen.queryByText("Fato")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Tentar novamente" })).not.toBeInTheDocument();
    expect(screen.getByRole("note", { name: "Aviso" })).toHaveTextContent("Valores fictícios, não são ofertas");
  });

  it("retry resends only on click", async () => {
    const postMessage = vi
      .fn()
      .mockRejectedValueOnce(new ApiError("http", "DB_UNAVAILABLE", 503, "t-503"))
      .mockResolvedValueOnce({ decision: decision("scenario1_ready"), traceId: "t-ok" });
    const { user } = renderWithSession(<App />, fakeClient({ postMessage: postMessage as never }));
    await sendMessage(user, screen, "minha mensagem");
    expect(await screen.findByTestId("error-banner")).toHaveTextContent(
      "Banco de dados indisponível. Tente em instantes.",
    );
    await new Promise((r) => setTimeout(r, 100));
    expect(postMessage).toHaveBeenCalledTimes(1); // no automatic retry
    await user.click(screen.getByRole("button", { name: "Tentar novamente" }));
    await waitFor(() => expect(postMessage).toHaveBeenCalledTimes(2));
    expect(postMessage.mock.calls[1][1].message).toBe("minha mensagem");
    expect(await screen.findByTestId("readiness-status")).toBeInTheDocument();
    expect(screen.queryByTestId("error-banner")).not.toBeInTheDocument();
    expect(screen.getAllByText(/minha mensagem/)).toHaveLength(1); // echoed once
  });

  it("network failure names the configured api url and offers retry", async () => {
    const client = fakeClient({ postMessage: failWith("NETWORK", null, null) as never });
    const { user } = renderWithSession(<App />, client);
    await sendMessage(user, screen, "oi");
    const banner = await screen.findByTestId("error-banner");
    expect(banner).toHaveTextContent("Não foi possível falar com a API.");
    expect(banner).toHaveTextContent("http://localhost:8001");
    expect(screen.getByRole("button", { name: "Tentar novamente" })).toBeInTheDocument();
  });

  it("maps invalid response shape and timeout", async () => {
    for (const [kind, code, text] of [
      ["shape", "BAD_SHAPE", "Resposta inesperada da API."],
      ["timeout", "TIMEOUT", "A API demorou demais para responder."],
    ] as const) {
      const postMessage = vi.fn().mockRejectedValue(new ApiError(kind, code, null, null));
      const { user, unmount } = renderWithSession(<App />, fakeClient({ postMessage: postMessage as never }));
      await sendMessage(user, screen, "oi");
      expect(await screen.findByTestId("error-banner")).toHaveTextContent(text);
      unmount();
    }
  });

  it("copy pill writes the trace id", async () => {
    const client = fakeClient({ postMessage: failWith("DB_UNAVAILABLE", 503, "trace-copy-1") as never });
    const { user } = renderWithSession(<App />, client);
    await sendMessage(user, screen, "oi");
    const banner = await screen.findByTestId("error-banner");
    await user.click(within(banner).getByRole("button", { name: /copiar/ }));
    expect(await navigator.clipboard.readText()).toBe("trace-copy-1");
    expect(await within(banner).findByRole("button", { name: /copiado/ })).toBeInTheDocument();
    expect(within(banner).getByRole("button", { name: "Tentar novamente" })).toBeInTheDocument();
  });

  it("403 renders the access view and no retry", async () => {
    const client = fakeClient({ postMessage: failWith("SESSION_CUSTOMER_MISMATCH", 403, "trace-403") as never });
    const { user } = renderWithSession(<App />, client);
    await sendMessage(user, screen, "oi");
    const banner = await screen.findByTestId("error-banner");
    expect(banner).toHaveClass("access-denied");
    expect(banner).toHaveTextContent("Este gerente não tem acesso a este cliente.");
    expect(banner).toHaveTextContent("403");
    expect(within(banner).queryByRole("button", { name: "Tentar novamente" })).not.toBeInTheDocument();
    expect(screen.queryByTestId("readiness-status")).not.toBeInTheDocument();
  });

  it("403 hides the panel grid and Nova conversa brings it back", async () => {
    const client = fakeClient({ postMessage: failWith("NOT_AUTHORIZED", 403, "trace-403") as never });
    const { user } = renderWithSession(<App />, client);
    await sendMessage(user, screen, "oi");
    const banner = await screen.findByTestId("error-banner");
    expect(banner).toHaveTextContent("NOT_AUTHORIZED");
    expect(banner).toHaveTextContent("trace-403");
    for (const id of ["conversation", "review", "readiness", "evidence", "topics", "scenarios"]) {
      expect(screen.queryByTestId(id)).not.toBeInTheDocument();
    }
    expect(screen.getByTestId("debug")).toBeInTheDocument();
    expect(screen.getByRole("banner")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Nova conversa" }));
    expect(await screen.findByTestId("conversation")).toBeInTheDocument();
    expect(screen.queryByTestId("error-banner")).not.toBeInTheDocument();
  });
});
