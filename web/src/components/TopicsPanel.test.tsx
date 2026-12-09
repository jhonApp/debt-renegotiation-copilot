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
  return { ...view, panel: within(screen.getByTestId("topics")) };
}

describe("TopicsPanel", () => {
  it("topic card shows title description and question", async () => {
    const { panel } = await show("scenario2_missing_capacity");
    const topic = decision("scenario2_missing_capacity").investigation_topics[0];
    expect(panel.getByRole("heading", { name: topic.title })).toBeInTheDocument();
    expect(panel.getByText(topic.description)).toBeInTheDocument();
    expect(panel.getByText(topic.question)).toBeInTheDocument();
    expect(panel.getByRole("button", { name: /Usar pergunta/ })).toBeInTheDocument();
  });

  it("use question fills the input without sending", async () => {
    const { panel, user, client } = await show("scenario2_missing_capacity");
    const topic = decision("scenario2_missing_capacity").investigation_topics[0];
    await user.click(panel.getByRole("button", { name: /Usar pergunta/ }));
    expect((screen.getByLabelText("Mensagem") as HTMLTextAreaElement).value).toBe(topic.question);
    expect(client.postMessage).toHaveBeenCalledTimes(1);
  });

  it("markup in a topic is rendered as text", async () => {
    const markup = '<b onmouseover="alert(1)">negrito</b><iframe src="x"></iframe>';
    const { panel } = await show("scenario2_missing_capacity", (d) => {
      d.investigation_topics[0].title = markup;
      d.investigation_topics[0].question = markup;
    });
    expect(panel.getAllByText(markup).length).toBeGreaterThanOrEqual(2);
    expect(document.querySelector("iframe")).toBeNull();
    expect(document.querySelector("b")).toBeNull();
  });

  it("shows the empty state", () => {
    renderWithSession(<App />);
    expect(screen.getByText("Nenhum tópico no momento.")).toBeInTheDocument();
  });
});
