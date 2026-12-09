import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { DECISION_LABEL } from "../copy/pt-BR";
import { decision, fakeClient, renderWithSession, sendMessage } from "../test/utils";

async function show(name = "scenario1_ready") {
  const d = decision(name);
  const client = fakeClient({ postMessage: vi.fn(async () => ({ decision: d, traceId: "t" })) as never });
  const view = renderWithSession(<App />, client);
  await sendMessage(view.user, screen, "oi");
  await screen.findByTestId("readiness-status");
  return { ...view, d, panel: within(screen.getByTestId("review")) };
}

describe("HumanReviewPanel", () => {
  it("registers a decision locally", async () => {
    const { user, d, panel } = await show();
    await user.click(panel.getByRole("radio", { name: d.simulation!.scenarios[0].label }));
    await user.type(panel.getByLabelText("Observação"), "Cliente aceita conversar");
    await user.click(panel.getByRole("button", { name: "Registrar decisão do gerente" }));
    const item = panel.getByTestId("decision");
    expect(within(item).getByText(DECISION_LABEL)).toBeInTheDocument();
    expect(item).toHaveTextContent(`Cenário escolhido: ${d.simulation!.scenarios[0].label}`);
    expect(item).toHaveTextContent("Cliente aceita conversar");
    await user.click(panel.getByRole("button", { name: "Registrar decisão do gerente" }));
    expect(panel.getAllByTestId("decision")).toHaveLength(2);
    expect(panel.getAllByTestId("decision")[1]).toHaveTextContent("Nenhum cenário escolhido");
  });

  it("decision is not sent to the api", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch");
    const { user, client, panel, d } = await show();
    await user.click(panel.getByRole("radio", { name: d.simulation!.scenarios[1].label }));
    await user.click(panel.getByRole("button", { name: "Registrar decisão do gerente" }));
    expect(client.postMessage).toHaveBeenCalledTimes(1); // only the original message
    expect(fetchSpy).not.toHaveBeenCalled();
    expect(JSON.stringify(Object.entries(window.localStorage))).not.toContain(d.simulation!.scenarios[1].label);
    expect(JSON.stringify(Object.entries(window.sessionStorage))).not.toContain(
      d.simulation!.scenarios[1].label,
    );
    fetchSpy.mockRestore();
  });

  it("scenario choice only when simulation succeeded", async () => {
    const { panel } = await show("scenario2_missing_capacity");
    expect(panel.queryAllByRole("radio")).toHaveLength(1); // only "Nenhum"
    expect(panel.getByText(/aparece quando a simulação for bem-sucedida/)).toBeInTheDocument();
  });

  it("note is limited to 500 characters", async () => {
    const { user, panel } = await show();
    const note = panel.getByLabelText("Observação") as HTMLTextAreaElement;
    await user.click(note);
    await user.paste("x".repeat(600));
    await waitFor(() => expect(note.value).toHaveLength(500));
    expect(panel.getByText("500/500")).toBeInTheDocument();
  });

  it("cannot register before a run and a new conversation clears decisions", async () => {
    const empty = renderWithSession(<App />);
    expect(within(screen.getByTestId("review")).getByRole("button", { name: /Registrar/ })).toBeDisabled();
    empty.unmount();
    const { user, panel } = await show();
    await user.click(panel.getByRole("button", { name: /Registrar/ }));
    await user.click(screen.getByRole("button", { name: "Nova conversa" }));
    expect(panel.queryByTestId("decision")).not.toBeInTheDocument();
  });
});
