import { describe, expect, it } from "vitest";
import { ERROR_COPY } from "../copy/pt-BR";
import { ApiError, errorCopy, KNOWN_ERROR_CODES } from "./errors";

describe("error mapping", () => {
  it("maps 403 to the access copy", () => {
    expect(errorCopy(new ApiError("http", "NOT_AUTHORIZED", 403, "t"))).toBe(
      "Este gerente não tem acesso a este cliente.",
    );
    expect(errorCopy(new ApiError("http", "SESSION_CUSTOMER_MISMATCH", 403, "t"))).toBe(
      "Este gerente não tem acesso a este cliente.",
    );
  });

  it("every error code has copy", () => {
    for (const code of KNOWN_ERROR_CODES) {
      expect(ERROR_COPY[code], code).toBeTruthy();
      expect(errorCopy(new ApiError("http", code, 400, null))).toBe(ERROR_COPY[code]);
    }
  });

  it("unknown code maps to internal", () => {
    expect(errorCopy(new ApiError("http", "SOMETHING_NEW", 418, null))).toBe("Erro interno.");
  });

  it("maps network, timeout and shape failures", () => {
    expect(errorCopy(new ApiError("network", "NETWORK", null, null))).toBe(
      "Não foi possível falar com a API.",
    );
    expect(errorCopy(new ApiError("timeout", "TIMEOUT", null, null))).toBe(
      "A API demorou demais para responder.",
    );
    expect(errorCopy(new ApiError("shape", "BAD_SHAPE", 200, null))).toBe(
      "Resposta inesperada da API.",
    );
  });
});
