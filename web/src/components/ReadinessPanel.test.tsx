import { screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { decision, fakeClient, renderWithSession, sendMessage } from "../test/utils";

async function show(name: string) {
  const d = decision(name);
  const client = fakeClient({ postMessage: vi.fn(async () => ({ decision: d, traceId: "t" })) as never });
  const view = renderWithSession(<App />, client);
  await sendMessage(view.user, screen, "oi");
  await screen.findByTestId("readiness-status");
  return { ...view, panel: within(screen.getByTestId("readiness")) };
}

describe("ReadinessPanel", () => {
  it("shows the empty state first", () => {
    renderWithSession(<App />);
    expect(screen.getByText(/A prontidão aparece depois/)).toBeInTheDocument();
  });

  it("groups blockers by resolution", async () => {
    const { panel } = await show("scenario3_income_conflict");
    expect(panel.getByTestId("readiness-status")).toHaveTextContent("Faltam informações");
    const group = document.querySelector('[data-resolution="ASK_CUSTOMER"]') as HTMLElement;
    expect(within(group).getByText("perguntar ao cliente")).toBeInTheDocument();
    expect(within(group).getByText(/Renda mensal declarada/)).toBeInTheDocument();
  });

  it("refresh system blocker has no topic and is explained", async () => {
    const { panel } = await show("scenario4_stale_balance");
    expect(
      panel.getByText("o sistema consulta de novo na próxima mensagem"),
    ).toBeInTheDocument();
    expect(screen.getByText("Nenhum tópico no momento.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Usar pergunta/ })).not.toBeInTheDocument();
  });

  it("human review blockers are shown as human review", async () => {
    const d = decision("scenario4_stale_balance");
    d.readiness.blockers = [{ rule_id: "R6", field: "contract", type: "UNKNOWN", resolution: "HUMAN_REVIEW", detail: null }];
    d.pending_blockers = [...d.readiness.blockers];
    const client = fakeClient({ postMessage: vi.fn(async () => ({ decision: d, traceId: "t" })) as never });
    const { user } = renderWithSession(<App />, client);
    await sendMessage(user, screen, "oi");
    const group = await screen.findByText("revisão humana");
    expect(group).toBeInTheDocument();
  });

  it("human referral shows notice and nothing else", async () => {
    const { panel } = await show("scenario5_unsupported");
    expect(panel.getByTestId("human-referral")).toHaveTextContent(/atendimento humano/);
    expect(panel.getByTestId("readiness-status")).toHaveTextContent("Fora do escopo");
    expect(screen.getByText("Nenhum tópico no momento.")).toBeInTheDocument();
    expect(panel.queryByText("Regras")).not.toBeInTheDocument();
  });
});
