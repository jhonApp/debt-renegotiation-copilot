// Package mcptools adapts domain services to MCP tools.
package mcptools

import (
	"encoding/json"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/apperror"
)

// ErrorBody is the JSON carried by every domain error result.
type ErrorBody struct {
	ErrorCode string `json:"error_code"`
	Message   string `json:"message"`
	TraceID   string `json:"trace_id"`
}

// ErrorResult builds the isError result of the contract; unknown errors become INTERNAL.
func ErrorResult(err error, traceID string) *mcp.CallToolResult {
	ae := apperror.From(err)
	body, _ := json.Marshal(ErrorBody{ErrorCode: string(ae.Code), Message: ae.Message, TraceID: traceID})
	return &mcp.CallToolResult{
		IsError: true,
		Content: []mcp.Content{&mcp.TextContent{Text: string(body)}},
	}
}
