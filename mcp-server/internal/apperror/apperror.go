// Package apperror defines the domain error codes of the MCP contract. It has no SDK dependency.
package apperror

import "errors"

type Code string

const (
	NotAuthorized Code = "NOT_AUTHORIZED"
	NotFound      Code = "NOT_FOUND"
	InvalidArgs   Code = "INVALID_ARGS"
	StaleContext  Code = "STALE_CONTEXT"
	Internal      Code = "INTERNAL"
)

type Error struct {
	Code    Code
	Message string // safe to return to the caller: never echoes caller-supplied values
	Err     error  // internal cause, logged only by code, never returned
}

func (e *Error) Error() string { return string(e.Code) + ": " + e.Message }
func (e *Error) Unwrap() error { return e.Err }

func New(code Code, message string) *Error { return &Error{Code: code, Message: message} }

func Wrap(code Code, message string, cause error) *Error {
	return &Error{Code: code, Message: message, Err: cause}
}

// From converts any error to an *Error; unknown errors become INTERNAL with a generic message.
func From(err error) *Error {
	var ae *Error
	if errors.As(err, &ae) {
		return ae
	}
	return Wrap(Internal, "internal error", err)
}
