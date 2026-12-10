import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StatusChip } from "./StatusChip";

describe("StatusChip", () => {
  it("renders icon and text for every status", () => {
    const labels: Record<string, string> = {
      READY: "Pronto para simular",
      NOT_READY: "Faltam informações",
      UNSUPPORTED: "Fora do escopo",
      ERROR: "Erro na avaliação",
    };
    for (const status of Object.keys(labels)) {
      const { container, unmount } = render(<StatusChip status={status} />);
      const chip = screen.getByTestId("readiness-status");
      expect(chip).toHaveTextContent(labels[status]);
      expect(chip).not.toHaveTextContent(status);
      expect(chip).toHaveAttribute("title", status);
      expect(container.querySelector("svg")).not.toBeNull();
      unmount();
    }
  });

  it("icon is decorative and text is present", () => {
    const { container } = render(<StatusChip status="READY" />);
    expect(container.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
    expect(screen.getByTestId("readiness-status")).toHaveTextContent("Pronto para simular");
    expect(container.querySelector(".chip-ready")).not.toBeNull();
  });
});
