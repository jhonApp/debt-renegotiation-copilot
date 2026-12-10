import { screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import App from "./App";
import { renderWithSession, sendMessage } from "./test/utils";

describe("App", () => {
  it("has landmarks and one h1", () => {
    renderWithSession(<App />);
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    expect(screen.getByRole("banner")).toBeInTheDocument();
    expect(screen.getByRole("main")).toBeInTheDocument();
    expect(screen.getByRole("note", { name: "Aviso" })).toBeInTheDocument();
    for (const name of ["Conversa", "Prontidão", "Contexto e evidências", "Tópicos de investigação"]) {
      expect(screen.getByRole("region", { name })).toBeInTheDocument();
    }
  });

  it("results region is aria-live polite", async () => {
    const { user } = renderWithSession(<App />);
    const live = screen.getByTestId("live-region");
    expect(live).toHaveAttribute("aria-live", "polite");
    expect(live).toHaveAttribute("role", "status");
    await sendMessage(user, screen, "oi");
    await within(live).findByText(/Resultado: pronto para simular/);
  });
});
