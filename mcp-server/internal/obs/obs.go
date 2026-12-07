// Package obs emits structured JSON events with the common fields of docs/observability.md.
// It never accepts content: forbidden keys are dropped.
package obs

import (
	"context"
	"io"
	"log/slog"
	"time"
)

type Fields struct {
	TraceID    string
	SessionID  string
	ManagerID  string
	CustomerID string
}

type Logger struct{ l *slog.Logger }

// Keys that must never be logged (message text, prompts, documents, personal data, amounts).
var forbidden = map[string]bool{
	"message": true, "prompt": true, "raw_output": true, "document_text": true,
	"payload": true, "name": true, "content": true,
}

func New(w io.Writer) *Logger {
	h := slog.NewJSONHandler(w, &slog.HandlerOptions{
		ReplaceAttr: func(groups []string, a slog.Attr) slog.Attr {
			if len(groups) > 0 {
				return a
			}
			switch a.Key {
			case slog.TimeKey:
				a.Key = "ts"
			case slog.LevelKey, slog.MessageKey:
				return slog.Attr{}
			}
			return a
		},
	})
	return &Logger{l: slog.New(h)}
}

// Event logs one event. status is ok|error|retry|skipped; errCode may be empty.
func (lg *Logger) Event(event, step, status string, f Fields, d time.Duration, errCode string, extra ...slog.Attr) {
	attrs := []slog.Attr{
		slog.String("trace_id", f.TraceID),
		slog.String("session_id", f.SessionID),
		slog.String("manager_id", f.ManagerID),
		slog.String("customer_id", f.CustomerID),
		slog.String("component", "go"),
		slog.String("event", event),
		slog.String("step", step),
		slog.String("status", status),
		slog.Int64("duration_ms", d.Milliseconds()),
		slog.String("error_code", errCode),
	}
	for _, a := range extra {
		if !forbidden[a.Key] {
			attrs = append(attrs, a)
		}
	}
	lg.l.LogAttrs(context.Background(), slog.LevelInfo, "", attrs...)
}
