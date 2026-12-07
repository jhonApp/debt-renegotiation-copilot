package mcptools

import (
	"encoding/json"
	"errors"
	"testing"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"agente-itau/mcp-server/internal/apperror"
)

func TestErrorResult_Shape(t *testing.T) {
	tests := []struct {
		name string
		err  error
		code string
	}{
		{"not authorized", apperror.New(apperror.NotAuthorized, "manager is not authorized for this customer"), "NOT_AUTHORIZED"},
		{"invalid args", apperror.New(apperror.InvalidArgs, "customer_id is invalid"), "INVALID_ARGS"},
		{"unknown error hides cause", errors.New("pq: password authentication failed"), "INTERNAL"},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			res := ErrorResult(tc.err, "tr-1")
			if !res.IsError || len(res.Content) != 1 {
				t.Fatalf("expected one content item and isError: %+v", res)
			}
			text, ok := res.Content[0].(*mcp.TextContent)
			if !ok {
				t.Fatalf("content is %T", res.Content[0])
			}
			var body map[string]string
			if err := json.Unmarshal([]byte(text.Text), &body); err != nil {
				t.Fatal(err)
			}
			if len(body) != 3 || body["error_code"] != tc.code || body["trace_id"] != "tr-1" || body["message"] == "" {
				t.Fatalf("unexpected body: %v", body)
			}
			if tc.code == "INTERNAL" && body["message"] != "internal error" {
				t.Fatalf("internal cause leaked: %v", body)
			}
		})
	}
}
