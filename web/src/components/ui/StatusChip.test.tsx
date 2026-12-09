import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { StatusChip } from "./StatusChip";

describe("StatusChip", () => {
  it("renders icon and text for every status", () => {
    for (const status of ["READY", "NOT_READY", "UNSUPPORTED", "ERROR"]) {
      const { container, unmount } = render(<StatusChip status={status} />);
      expect(screen.getByTestId("readiness-status")).toHaveTextContent(`(${status})`);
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
