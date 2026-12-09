import { screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { decision, fakeClient, renderWithSession, sendMessage } from "../test/utils";

async function show(name: string, mutate?: (d: ReturnType<typeof decision>) => void) {
  const d = decision(name);
  mutate?.(d);
  const client = fakeClient({ postMessage: vi.fn(async () => ({ decision: d, traceId: "t" })) as never });
  const view = renderWithSession(<App />, client);
  await sendMessage(view.user, screen, "oi");
  await screen.findByTestId("readiness-status");
  return { ...view, panel: within(screen.getByTestId("evidence")) };
}

describe("EvidencePanel", () => {
  it("renders facts hypotheses and conflicts with distinct labels", async () => {
    const { panel } = await show("scenario3_income_conflict", (d) => {
      d.evidence.hypotheses = [{ statement: "Cliente pode ter outra renda", evidence_refs: ["msg-1"] }];
    });
    const facts = panel.getAllByText("Fato");
    expect(facts.length).toBeGreaterThanOrEqual(2);
    expect(panel.getByText("Hipótese (não confirmada)")).toBeInTheDocument();
    expect(panel.getByText("Conflito")).toBeInTheDocument();
    expect(panel.getAllByText("Capacidade mensal de pagamento").length).toBeGreaterThan(0);
    expect(panel.getAllByText(/R\$/).length).toBeGreaterThan(0); // money in BRL
    const kinds = Array.from(document.querySelectorAll("[data-kind]")).map((e) => e.getAttribute("data-kind"));
    expect(new Set(kinds)).toEqual(new Set(["fact", "hypothesis", "conflict"]));
  });

  it("a hypothesis is never labelled as a fact", async () => {
    const { panel } = await show("scenario2_missing_capacity", (d) => {
      d.evidence.facts = [];
      d.evidence.hypotheses = [{ statement: "Talvez queira prazo maior", evidence_refs: ["msg-1"] }];
    });
    const item = panel.getByText(/Talvez queira prazo maior/).closest("li");
    expect(item).toHaveAttribute("data-kind", "hypothesis");
    expect(within(item as HTMLElement).queryByText("Fato")).not.toBeInTheDocument();
    expect(within(item as HTMLElement).getByText("Hipótese (não confirmada)")).toBeInTheDocument();
  });

  it("blocking conflicts are tagged", async () => {
    const { panel } = await show("scenario3_income_conflict", (d) => {
      d.evidence.conflicts = [
        { field: "declared_monthly_income", sources: ["conversation", "mcp"], blocking: true },
        { field: "other_field", sources: ["a", "b"], blocking: false },
      ];
    });
    const [blocking, plain] = Array.from(document.querySelectorAll('[data-kind="conflict"]')) as HTMLElement[];
    expect(within(blocking).getByText("bloqueante")).toBeInTheDocument();
    expect(within(plain).queryByText("bloqueante")).not.toBeInTheDocument();
    expect(panel.getByText("conversation × mcp")).toBeInTheDocument();
  });

  it("correct prefills the input", async () => {
    const { user, client, panel } = await show("scenario1_ready");
    await user.click(panel.getAllByRole("button", { name: /Corrigir/ })[0]);
    const input = screen.getByLabelText("Mensagem") as HTMLTextAreaElement;
    expect(input.value).toMatch(/^Corrigindo: [a-z_]+: $/);
    expect(client.postMessage).toHaveBeenCalledTimes(1); // nothing sent by the click
    expect(input).toHaveFocus();
  });

  it("markup in a fact is rendered as text", async () => {
    const markup = '<img src=x onerror="window.__pwned=1"><script>window.__pwned=1</script>';
    const { panel } = await show("scenario1_ready", (d) => {
      d.evidence.facts[0].source = markup;
      d.evidence.hypotheses = [{ statement: markup, evidence_refs: ["msg-1"] }];
    });
    expect(panel.getAllByText(new RegExp("<img src=x", "")).length).toBeGreaterThan(0);
    expect(document.querySelector("img")).toBeNull();
    expect(document.querySelector("script")).toBeNull();
    expect((window as unknown as { __pwned?: number }).__pwned).toBeUndefined();
  });

  it("shows the empty state before any message", () => {
    renderWithSession(<App />);
    expect(screen.getByText("Sem evidências ainda.")).toBeInTheDocument();
  });
});
