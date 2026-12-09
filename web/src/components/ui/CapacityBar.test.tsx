import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "../../App";
import { decision, fakeClient, renderWithSession, replyWith, sendMessage } from "../../test/utils";
import { CapacityBar } from "./CapacityBar";

describe("CapacityBar", () => {
  it("shows no number", () => {
    const { container } = render(<CapacityBar installmentCents={97500} capacityCents={120000} scale={198000} />);
    expect(container.textContent).toBe("");
    expect(container.querySelector(".capbar")).toHaveAttribute("aria-hidden", "true");
    const fill = container.querySelector(".capbar-fill") as HTMLElement;
    const mark = container.querySelector(".capbar-mark") as HTMLElement;
    expect(fill.style.width).toMatch(/^\d+(\.\d+)?%$/);
    expect(mark.style.left).toMatch(/^\d+(\.\d+)?%$/);
  });

  it("is not drawn without a scale", () => {
    const { container } = render(<CapacityBar installmentCents={1} capacityCents={0} scale={null} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("label comes from fits_capacity", async () => {
    const d = decision("scenario1_ready");
    // geometry says one thing, the API flag says the opposite: the label follows the flag
    d.simulation!.scenarios = d.simulation!.scenarios.map((s, i) => ({ ...s, fits_capacity: i === 0 }));
    const { user } = renderWithSession(<App />, fakeClient({ postMessage: replyWith(d) as never }));
    await sendMessage(user, screen, "oi");
    const cards = await screen.findAllByTestId("scenario");
    expect(within(cards[0]).getByText("cabe na capacidade")).toBeInTheDocument();
    expect(within(cards[1]).getByText("não cabe na capacidade")).toBeInTheDocument();
    expect(screen.getAllByTestId("capacity-bar")).toHaveLength(cards.length);
  });

  it("draws no bar when the capacity is not positive but keeps the badge", async () => {
    const d = decision("scenario1_ready");
    d.simulation!.monthly_capacity_cents = 0;
    const { user } = renderWithSession(<App />, fakeClient({ postMessage: replyWith(d) as never }));
    await sendMessage(user, screen, "oi");
    const cards = await screen.findAllByTestId("scenario");
    expect(screen.queryAllByTestId("capacity-bar")).toHaveLength(0);
    expect(within(cards[0]).getByText(/capacidade/)).toBeInTheDocument();
  });
});
