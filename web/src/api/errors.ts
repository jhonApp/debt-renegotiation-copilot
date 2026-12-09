import {
  BAD_SHAPE_ERROR,
  ERROR_COPY,
  NETWORK_ERROR,
  TIMEOUT_ERROR,
} from "../copy/pt-BR";

export type ApiErrorKind = "http" | "network" | "timeout" | "shape";

/** A typed failure of an API call. `message` is never the server text. */
export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  readonly code: string;
  readonly traceId: string | null;

  constructor(kind: ApiErrorKind, code: string, status: number | null, traceId: string | null) {
    super(code);
    this.name = "ApiError";
    this.kind = kind;
    this.code = code;
    this.status = status;
    this.traceId = traceId;
  }
}

/** 403: the manager is not linked to the customer (the screen shows the access view, no data). */
export function isAccessDenied(error: ApiError): boolean {
  return error.kind === "http" && error.status === 403;
}

/** The pt-BR text for an error; unknown codes read as an internal error. */
export function errorCopy(error: ApiError): string {
  switch (error.kind) {
    case "network":
      return NETWORK_ERROR;
    case "timeout":
      return TIMEOUT_ERROR;
    case "shape":
      return BAD_SHAPE_ERROR;
    default:
      return ERROR_COPY[error.code] ?? ERROR_COPY.INTERNAL;
  }
}

/** The error codes of api/app/http/errors.py (each has copy). */
export const KNOWN_ERROR_CODES = [
  "INVALID_ARGS",
  "UNAUTHENTICATED",
  "NOT_AUTHORIZED",
  "SESSION_CUSTOMER_MISMATCH",
  "NOT_FOUND",
  "SESSION_CONFLICT",
  "INTERNAL",
  "DB_UNAVAILABLE",
] as const;
