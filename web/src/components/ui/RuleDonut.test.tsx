import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { RuleDonut } from "./RuleDonut";

describe("RuleDonut", () => {
  it("has an accessible label and counts", () => {
    render(
      <RuleDonut
        status="NOT_READY"
        rules={[
          { rule_id: "R1", result: "PASS" },
          { rule_id: "R2", result: "PASS" },
          { rule_id: "R3", result: "BLOCK" },
          { rule_id: "R4", result: "SKIPPED" },
        ]}
      />,
    );
    const img = screen.getByRole("img");
    expect(img).toHaveAttribute("aria-label", "2 de 4 regras aprovadas, 1 bloqueadas, 1 não avaliadas");
    expect(img).toHaveTextContent("2/4");
    expect(img.querySelectorAll("circle")).toHaveLength(4);
    expect(img.querySelector(".seg-PASS")).not.toBeNull();
    expect(img.querySelector(".seg-BLOCK")).not.toBeNull();
    expect(img.querySelector(".seg-SKIPPED")).not.toBeNull();
  });

  it("draws nothing without rules or for UNSUPPORTED", () => {
    const { container, rerender } = render(<RuleDonut rules={[]} status="READY" />);
    expect(container).toBeEmptyDOMElement();
    rerender(<RuleDonut rules={[{ rule_id: "R1", result: "SKIPPED" }]} status="UNSUPPORTED" />);
    expect(container).toBeEmptyDOMElement();
  });
});
