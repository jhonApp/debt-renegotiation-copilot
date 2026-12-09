import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TimelineBar } from "./TimelineBars";

describe("TimelineBar", () => {
  it("colours llm calls orange and others graphite", () => {
    render(
      <>
        <TimelineBar event="llm.call" offsetPct={10} widthPct={20} />
        <TimelineBar event="mcp.call" offsetPct={30.5} widthPct={2} />
      </>,
    );
    const [llm, other] = screen.getAllByTestId("timeline-bar");
    expect(llm).toHaveClass("tl-llm");
    expect(other).toHaveClass("tl-other");
    expect(llm.style.left).toBe("10%");
    expect(llm.style.width).toBe("20%");
    expect(other.style.left).toBe("30.5%");
  });
});
