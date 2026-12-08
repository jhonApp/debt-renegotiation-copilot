import { screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { DISCLAIMER } from "../copy/pt-BR";
import { decision, fakeClient, renderWithSession, sendMessage } from "../test/utils";

type D = ReturnType<typeof decision>;

async function show(d: D) {
  const client = fakeClient({ postMessage: vi.fn(async () => ({ decision: d, traceId: "t" })) as never });
  const view = renderWithSession(<App />, client);
  await sendMessage(view.user, screen, "oi");
  await screen.findByTestId("readiness-status");
  return within(screen.getByTestId("scenarios"));
}

describe("ScenariosPanel", () => {
  it("repeats the disclaimer inside the panel", async () => {
    const empty = renderWithSession(<App />);
    expect(within(screen.getByTestId("scenarios")).getByText(DISCLAIMER)).toBeInTheDocument();
    empty.unmount();
    const panel = await show(decision("scenario1_ready"));
    expect(panel.getByText(DISCLAIMER)).toBeInTheDocument();
  });

  it("renders every scenario with fits capacity badge", async () => {
    const d = decision("scenario1_ready");
    const panel = await show(d);
    const cards = panel.getAllByTestId("scenario");
    expect(cards).toHaveLength(d.simulation!.scenarios.length);
    expect(cards.length).toBeGreaterThanOrEqual(2);
    for (const [i, card] of cards.entries()) {
      const s = d.simulation!.scenarios[i];
      expect(within(card).getByText(s.label)).toBeInTheDocument();
      expect(within(card).getByText(/Prazo: \d+ meses/)).toBeInTheDocument();
      expect(within(card).getAllByText(/R\$ [\d.]+,\d{2}/).length).toBe(3);
      expect(
        within(card).getByText(s.fits_capacity ? "cabe na capacidade" : "não cabe na capacidade"),
      ).toBeInTheDocument();
    }
  });

  it("does not hide scenarios that do not fit", async () => {
    const d = decision("scenario1_ready");
    d.simulation!.scenarios = d.simulation!.scenarios.map((s) => ({ ...s, fits_capacity: false }));
    const panel = await show(d);
    expect(panel.getAllByTestId("scenario")).toHaveLength(d.simulation!.scenarios.length);
    expect(panel.getAllByText("não cabe na capacidade")).toHaveLength(d.simulation!.scenarios.length);
    expect(panel.queryByText("cabe na capacidade")).not.toBeInTheDocument();
  });

  it("non success status shows message and no numbers", async () => {
    for (const status of ["NO_SCENARIOS", "STALE_CONTEXT", "ERROR"] as const) {
      const d = decision("scenario1_ready");
      d.simulation!.status = status;
      const panel = await show(d);
      expect(panel.getByTestId("simulation-message")).toBeInTheDocument();
      expect(panel.queryByText(/R\$/)).not.toBeInTheDocument();
      expect(panel.queryAllByTestId("scenario")).toHaveLength(0);
      document.body.innerHTML = "";
    }
  });

  it("a null simulation shows a message and no numbers", async () => {
    const panel = await show(decision("scenario2_missing_capacity"));
    expect(panel.getByText("Sem simulação para esta resposta.")).toBeInTheDocument();
    expect(panel.queryByText(/R\$/)).not.toBeInTheDocument();
  });

  it("never presents a simulation as an offer or a contracting action", async () => {
    const panel = await show(decision("scenario1_ready"));
    expect(panel.queryByRole("button")).not.toBeInTheDocument();
    expect(panel.queryByText(/contratar|aceitar|aprovar/i)).not.toBeInTheDocument();
  });
});
