import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "../App";
import { KEYS } from "../state/storage";
import { fakeClient, HEALTH_OK, renderWithSession, sendMessage } from "../test/utils";

describe("Header", () => {
  it("lists the seeded managers and customers", () => {
    renderWithSession(<App />);
    const manager = screen.getByLabelText("Gerente");
    expect(within(manager).getByRole("option", { name: "Gerente Exemplo Um" })).toBeInTheDocument();
    expect(within(manager).getByRole("option", { name: "Gerente Exemplo Dois" })).toBeInTheDocument();
    expect(within(manager).getByRole("option", { name: "Outro" })).toBeInTheDocument();
    const customer = screen.getByLabelText("Cliente");
    expect(within(customer).getAllByRole("option")).toHaveLength(5);
    expect(within(customer).getByRole("option", { name: "Ana Exemplo Souza" })).toBeInTheDocument();
    expect(screen.queryByLabelText(/senha|password|token/i)).not.toBeInTheDocument();
  });

  it("rejects an invalid free manager id", async () => {
    const { user } = renderWithSession(<App />);
    await user.selectOptions(screen.getByLabelText("Gerente"), "Outro");
    const field = screen.getByLabelText("Id do gerente");
    await user.type(field, "bad id!");
    await user.click(screen.getByRole("button", { name: "Usar" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Id inválido");
    expect(window.sessionStorage.getItem(KEYS.manager)).toBe("mgr-001");
    await user.clear(field);
    await user.type(field, "mgr-001");
    await user.click(screen.getByRole("button", { name: "Usar" }));
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    await user.clear(field);
    await user.type(field, "x".repeat(65));
    await user.click(screen.getByRole("button", { name: "Usar" }));
    expect(screen.getByRole("alert")).toBeInTheDocument();
  });

  it("changing manager starts a new session", async () => {
    const { user } = renderWithSession(<App />);
    const before = window.sessionStorage.getItem(KEYS.session);
    await sendMessage(user, screen, "oi");
    await screen.findByTestId("readiness-status");
    await user.selectOptions(screen.getByLabelText("Gerente"), "Gerente Exemplo Dois");
    await waitFor(() => expect(window.sessionStorage.getItem(KEYS.manager)).toBe("mgr-002"));
    expect(window.sessionStorage.getItem(KEYS.session)).not.toBe(before);
    expect(screen.queryByTestId("readiness-status")).not.toBeInTheDocument();
    expect(screen.getByText(/Nenhuma mensagem ainda/)).toBeInTheDocument();
  });

  it("changing customer clears the panels", async () => {
    const { user } = renderWithSession(<App />);
    await sendMessage(user, screen, "oi");
    await screen.findByTestId("readiness-status");
    await user.selectOptions(screen.getByLabelText("Cliente"), "Bruno Teste Lima");
    expect(screen.queryByTestId("readiness-status")).not.toBeInTheDocument();
  });

  it("shows llm not configured", async () => {
    renderWithSession(
      <App />,
      fakeClient({ getHealth: async () => ({ ...HEALTH_OK, llm_configured: false }) }),
    );
    expect(await screen.findByText(/Modelo de linguagem não configurado/)).toBeInTheDocument();
  });
});
