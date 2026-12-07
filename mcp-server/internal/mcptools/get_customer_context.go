package mcptools

import (
	"context"
	"encoding/json"
	"fmt"
	"log/slog"
	"regexp"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/apperror"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/authz"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/customer"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/obs"
)

const ToolName = "get_customer_context"

// ContextService is implemented by customer.Service.
type ContextService interface {
	GetContext(ctx context.Context, customerID string) (*customer.Response, error)
}

type Deps struct {
	Links   authz.LinkChecker
	Service ContextService
	Log     *obs.Logger
	Now     func() time.Time // defaults to time.Now
}

// Input mirrors the tool arguments. Fields are validated here (not by the SDK schema)
// so that bad input always becomes INVALID_ARGS with our error body.
type Input struct {
	CustomerID string `json:"customer_id"`
	ManagerID  string `json:"manager_id"`
	SessionID  string `json:"session_id"`
	TraceID    string `json:"trace_id"`
}

var idPattern = regexp.MustCompile(`^[A-Za-z0-9_-]{1,64}$`)

func validate(in Input) *apperror.Error {
	for _, f := range []struct{ name, value string }{
		{"customer_id", in.CustomerID}, {"manager_id", in.ManagerID},
		{"session_id", in.SessionID}, {"trace_id", in.TraceID},
	} {
		if !idPattern.MatchString(f.value) {
			return apperror.New(apperror.InvalidArgs, f.name+" is required (1-64 chars of A-Z, a-z, 0-9, _ or -)")
		}
	}
	return nil
}

func inputSchema() map[string]any {
	str := map[string]any{"type": "string", "minLength": 1, "maxLength": 64}
	return map[string]any{
		"type": "object",
		"properties": map[string]any{
			"customer_id": str, "manager_id": str, "session_id": str, "trace_id": str,
		},
		// "required" is intentionally left to our own validation (INVALID_ARGS).
	}
}

func (d Deps) tool() *mcp.Tool {
	return &mcp.Tool{
		Name: ToolName,
		Description: "Read-only. Returns the customer profile, contracts with debts and the current " +
			"renegotiation conditions, each with as_of, source and age. Requires manager_id linked to customer_id.",
		InputSchema: inputSchema(),
	}
}

func (d Deps) handle(ctx context.Context, req *mcp.CallToolRequest) (result *mcp.CallToolResult, _ error) {
	now := d.Now
	if now == nil {
		now = time.Now
	}
	start := now()
	var in Input
	fields := obs.Fields{}
	decision := "n/a"

	logResponse := func(status, code string) {
		d.Log.Event("tool.response", ToolName, status, fields, now().Sub(start), code, slog.String("authz", decision))
	}
	// A handler panic must not crash the server or leak details.
	defer func() {
		if r := recover(); r != nil {
			logResponse("error", string(apperror.Internal))
			result = ErrorResult(apperror.New(apperror.Internal, "internal error"), fields.TraceID)
		}
	}()

	if raw := req.Params.Arguments; len(raw) > 0 {
		if err := json.Unmarshal(raw, &in); err != nil {
			in = Input{}
		}
	}
	// Only well-formed ids are echoed into logs and error bodies.
	if idPattern.MatchString(in.TraceID) {
		fields.TraceID = in.TraceID
	}
	if idPattern.MatchString(in.SessionID) {
		fields.SessionID = in.SessionID
	}
	if idPattern.MatchString(in.ManagerID) {
		fields.ManagerID = in.ManagerID
	}
	if idPattern.MatchString(in.CustomerID) {
		fields.CustomerID = in.CustomerID
	}
	d.Log.Event("tool.request", ToolName, "ok", fields, 0, "")

	if verr := validate(in); verr != nil {
		logResponse("error", string(verr.Code))
		return ErrorResult(verr, fields.TraceID), nil
	}

	dec, err := authz.Check(ctx, d.Links, in.ManagerID, in.CustomerID)
	decision = string(dec)
	if err != nil {
		logResponse("error", string(apperror.Internal))
		return ErrorResult(apperror.Wrap(apperror.Internal, "internal error", err), fields.TraceID), nil
	}
	if dec != authz.Allow {
		e := apperror.New(apperror.NotAuthorized, "manager is not authorized for this customer")
		logResponse("error", string(e.Code))
		return ErrorResult(e, fields.TraceID), nil
	}

	resp, err := d.Service.GetContext(ctx, in.CustomerID)
	if err != nil {
		ae := apperror.From(err)
		logResponse("error", string(ae.Code))
		return ErrorResult(ae, fields.TraceID), nil
	}
	body, err := json.Marshal(resp)
	if err != nil {
		logResponse("error", string(apperror.Internal))
		return ErrorResult(fmt.Errorf("marshal: %w", err), fields.TraceID), nil
	}
	logResponse("ok", "")
	return &mcp.CallToolResult{
		Content:           []mcp.Content{&mcp.TextContent{Text: string(body)}},
		StructuredContent: resp,
	}, nil
}
