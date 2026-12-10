import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { decision, fakeClient, renderWithSession, sendMessage } from "../test/utils";

describe("ConversationPanel", () => {
  it("enforces the 4000 character limit", () => {
    renderWithSession(<App />);
    const input = screen.getByLabelText("Mensagem");
    const send = screen.getByRole("button", { name: "Enviar" });
    expect(send).toBeDisabled();
    fireEvent.change(input, { target: { value: "a".repeat(4000) } });
    expect(screen.getByText("4000/4000")).toBeInTheDocument();
    expect(send).toBeEnabled();
    fireEvent.change(input, { target: { value: "a".repeat(4001) } });
    expect(screen.getByText("4001/4000")).toBeInTheDocument();
    expect(send).toBeDisabled();
    fireEvent.change(input, { target: { value: "   " } });
    expect(send).toBeDisabled();
  });

  it("shows loading and disables send while pending", async () => {
    let resolve: (value: unknown) => void = () => undefined;
    const client = fakeClient({
      postMessage: vi.fn(() => new Promise((r) => (resolve = r))) as never,
    });
    const { user } = renderWithSession(<App />, client);
    await sendMessage(user, screen, "primeira");
    expect(screen.getByText(/primeira/)).toBeInTheDocument(); // echoed at once
    expect(screen.getByRole("button", { name: /Enviando/ })).toBeDisabled();
    expect(screen.getByTestId("readiness")).toHaveAttribute("aria-busy", "true");
    expect(screen.getByTestId("evidence")).toHaveAttribute("aria-busy", "true");
    // two quick sends: the second one is blocked
    fireEvent.change(screen.getByLabelText("Mensagem"), { target: { value: "segunda" } });
    fireEvent.keyDown(screen.getByLabelText("Mensagem"), { key: "Enter" });
    expect(client.postMessage).toHaveBeenCalledTimes(1);
    resolve({ decision: decision("scenario1_ready"), traceId: "t" });
    await waitFor(() => expect(screen.getByTestId("readiness")).toHaveAttribute("aria-busy", "false"));
    expect(
      await within(screen.getByTestId("conversation")).findByText(/Resultado: pronto para simular/),
    ).toBeInTheDocument();
  });

  it("enter sends and shift enter inserts a newline", async () => {
    const client = fakeClient();
    const { user } = renderWithSession(<App />, client);
    const input = screen.getByLabelText("Mensagem");
    await user.click(input);
    await user.keyboard("linha um{Shift>}{Enter}{/Shift}linha dois");
    expect(client.postMessage).not.toHaveBeenCalled();
    expect((input as HTMLTextAreaElement).value).toBe("linha um\nlinha dois");
    await user.keyboard("{Enter}");
    await waitFor(() => expect(client.postMessage).toHaveBeenCalledTimes(1));
    const [manager, request] = (client.postMessage as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(manager).toBe("mgr-001");
    expect(request).toMatchObject({ schema_version: "1", customer_id: "cus-001", message: "linha um\nlinha dois" });
    expect(request.session_id).toMatch(/^[0-9a-f-]{36}$/);
    await waitFor(() => expect((input as HTMLTextAreaElement).value).toBe(""));
  });

  it("controls are labelled and keyboard operable", async () => {
    const client = fakeClient();
    const { user } = renderWithSession(<App />, client);
    await user.tab(); // reaches a control with a visible focus target
    expect(document.activeElement).not.toBe(document.body);
    expect(screen.getByLabelText("Mensagem")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Nova conversa" })).toBeInTheDocument();
    await user.click(screen.getByLabelText("Mensagem"));
    await user.keyboard("oi");
    await user.tab();
    expect(screen.getByRole("button", { name: "Enviar" })).toHaveFocus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(client.postMessage).toHaveBeenCalled());
  });

  it("shows the outcome line of a run", async () => {
    const { user } = renderWithSession(<App />, fakeClient({
      postMessage: vi.fn(async () => ({ decision: decision("scenario2_missing_capacity"), traceId: "t" })) as never,
    }));
    await sendMessage(user, screen, "oi");
    const panel = within(screen.getByTestId("conversation"));
    expect(await panel.findByText("Resultado: faltam informações · investigação · 1 tópico")).toBeInTheDocument();
  });

  it("new conversation clears the screen", async () => {
    const { user } = renderWithSession(<App />);
    await sendMessage(user, screen, "oi");
    await screen.findByTestId("readiness-status");
    await user.click(screen.getByRole("button", { name: "Nova conversa" }));
    expect(screen.queryByTestId("readiness-status")).not.toBeInTheDocument();
    expect(screen.getByText(/Nenhuma mensagem ainda/)).toBeInTheDocument();
  });
});
