package obs

import (
	"bytes"
	"encoding/json"
	"log/slog"
	"strings"
	"testing"
	"time"
)

func TestLogger_CommonFields(t *testing.T) {
	var buf bytes.Buffer
	lg := New(&buf)
	f := Fields{TraceID: "tr-1", SessionID: "s-1", ManagerID: "mgr-001", CustomerID: "cus-001"}
	lg.Event("tool.response", "get_customer_context", "ok", f, 12*time.Millisecond, "",
		slog.String("authz", "allow"), slog.String("name", "Ana"), slog.String("prompt", "x"))

	var got map[string]any
	if err := json.Unmarshal(bytes.TrimSpace(buf.Bytes()), &got); err != nil {
		t.Fatalf("not JSON: %v: %s", err, buf.String())
	}
	for _, key := range []string{"ts", "trace_id", "session_id", "manager_id", "customer_id", "component", "event", "step", "status", "duration_ms", "error_code", "authz"} {
		if _, ok := got[key]; !ok {
			t.Errorf("missing field %q in %s", key, buf.String())
		}
	}
	if got["component"] != "go" || got["trace_id"] != "tr-1" || got["duration_ms"] != float64(12) {
		t.Errorf("unexpected values: %v", got)
	}
	for _, key := range []string{"name", "prompt", "level", "msg", "time"} {
		if _, ok := got[key]; ok {
			t.Errorf("field %q must not be logged", key)
		}
	}
	if strings.Contains(buf.String(), "Ana") {
		t.Error("forbidden value leaked into the log")
	}
}
