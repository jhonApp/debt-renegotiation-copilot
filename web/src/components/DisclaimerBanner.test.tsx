import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { DISCLAIMER, SIMULATED_AUTH } from "../copy/pt-BR";
import { failWith, fakeClient, renderWithSession, sendMessage } from "../test/utils";

describe("DisclaimerBanner", () => {
  it("shows the disclaimer in every state", async () => {
    // empty
    const first = renderWithSession(<App />);
    expect(within(screen.getByRole("note", { name: "Aviso" })).getByText(DISCLAIMER)).toBeVisible();
    expect(screen.getByText(SIMULATED_AUTH)).toBeVisible();
    // loading
    let release: () => void = () => undefined;
    const pendingClient = fakeClient({
      postMessage: vi.fn(
        () =>
          new Promise((resolve) => {
            release = () => resolve(new Promise(() => undefined));
          }),
      ) as never,
    });
    first.unmount();
    const second = renderWithSession(<App />, pendingClient);
    await sendMessage(second.user, screen, "oi");
    await waitFor(() => expect(screen.getByRole("button", { name: /Enviando/ })).toBeDisabled());
    expect(within(screen.getByRole("note", { name: "Aviso" })).getByText(DISCLAIMER)).toBeVisible();
    release();
    second.unmount();
    // error
    const failing = fakeClient({ postMessage: failWith("NOT_AUTHORIZED", 403) as never });
    const third = renderWithSession(<App />, failing);
    await sendMessage(third.user, screen, "oi");
    await waitFor(() => expect(failing.postMessage).toHaveBeenCalled());
    await waitFor(() => expect(screen.getByRole("button", { name: "Enviar" })).toBeInTheDocument());
    expect(within(screen.getByRole("note", { name: "Aviso" })).getByText(DISCLAIMER)).toBeVisible();
  });
});
