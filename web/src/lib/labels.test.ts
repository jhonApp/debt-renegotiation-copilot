import { describe, expect, it } from "vitest";
import { blockerTitle, conflictSourceLabel, fieldLabel, objectiveLabel, ruleName, ruleResultLabel, scenarioName, sourceLabel } from "./labels";

describe("labels", () => {
  it("maps objectives and falls back to the raw value", () => {
    expect(objectiveLabel("REDUCE_INSTALLMENT")).toBe("reduzir parcela");
    expect(objectiveLabel("SOMETHING_NEW")).toBe("SOMETHING_NEW");
  });

  it("maps fields, including balance:<contract>", () => {
    expect(fieldLabel("balance:ctr-001")).toBe("Saldo do contrato ctr-001");
    expect(fieldLabel("balance:")).toBe("balance:");
    expect(fieldLabel("unknown_field")).toBe("unknown_field");
  });

  it("maps sources and conflict sources", () => {
    expect(sourceLabel("conversation")).toBe("conversa");
    expect(sourceLabel("mcp")).toBe("mcp");
    expect(conflictSourceLabel("conversation:msg-1")).toBe("conversa · msg-1");
    expect(conflictSourceLabel("mcp")).toBe("mcp");
    expect(conflictSourceLabel("other:x")).toBe("other:x");
  });

  it("maps rule names, results and blocker titles", () => {
    expect(ruleName("R-UNKNOWN")).toBe("R-UNKNOWN");
    expect(ruleResultLabel("PASS")).toBe("aprovada");
    expect(ruleResultLabel("BLOCK")).toBe("falhou");
    expect(ruleResultLabel("SKIPPED")).toBe("não avaliada");
    expect(blockerTitle("MISSING_FIELD")).toBe("Dado ausente");
    expect(blockerTitle("NOPE")).toBe("Pendência");
  });

  it("cuts the term suffix only when it equals the term", () => {
    expect(scenarioName("Parcela menor - 48 meses", 48)).toBe("Parcela menor");
    expect(scenarioName("Parcela menor - 48 meses", 36)).toBe("Parcela menor - 48 meses");
    expect(scenarioName("Quitação", 12)).toBe("Quitação");
  });
});
