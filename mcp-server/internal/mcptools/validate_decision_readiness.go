package mcptools

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"regexp"
	"strings"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/apperror"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/authz"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/obs"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/readiness"
)

const ReadinessToolName = "validate_decision_readiness"

const (
	maxConflicts     = 20
	maxCapacityCents = 9007199254740991 // 2^53-1: exact in JSON numbers for every client
)

var (
	versionPattern = regexp.MustCompile(`^[A-Za-z0-9_.-]{1,64}$`)
	objectives     = map[string]bool{"REDUCE_INSTALLMENT": true, "PAY_OFF_FASTER": true}
)

// ReadinessService is implemented by readiness.Service.
type ReadinessService interface {
	Validate(ctx context.Context, customerID string, conv readiness.Conversation, contextVersion int) (readiness.Result, error)
}

type ReadinessDeps struct {
	Links   authz.LinkChecker
	Service ReadinessService
	Log     *obs.Logger
	Now     func() time.Time // defaults to time.Now
}

// ReadinessInput mirrors the tool arguments (spec Section 5). Fields are validated here so that
// bad input always becomes INVALID_ARGS with our error body.
type ReadinessInput struct {
	CustomerID           string               `json:"customer_id"`
	ManagerID            string               `json:"manager_id"`
	SessionID            string               `json:"session_id"`
	TraceID              string               `json:"trace_id"`
	ContextVersion       *int                 `json:"context_version"`
	ContractID           string               `json:"contract_id"`
	ConditionsVersion    string               `json:"conditions_version"`
	Objective            string               `json:"objective"`
	ObjectiveConfirmed   bool                 `json:"objective_confirmed"`
	MonthlyCapacityCents *int64               `json:"monthly_capacity_cents"`
	CapacityConfirmed    bool                 `json:"capacity_confirmed"`
	Conflicts            []readiness.Conflict `json:"conflicts"`
}

func invalid(field string) *apperror.Error {
	return apperror.New(apperror.InvalidArgs, field+" is invalid or missing")
}

func validateReadiness(in ReadinessInput) *apperror.Error {
	for _, f := range []struct{ name, value string }{
		{"customer_id", in.CustomerID}, {"manager_id", in.ManagerID},
		{"session_id", in.SessionID}, {"trace_id", in.TraceID},
	} {
		if !idPattern.MatchString(f.value) {
			return invalid(f.name)
		}
	}
	if in.ContextVersion == nil || *in.ContextVersion < 0 {
		return invalid("context_version")
	}
	if in.ContractID != "" && !idPattern.MatchString(in.ContractID) {
		return invalid("contract_id")
	}
	if in.ConditionsVersion != "" && !versionPattern.MatchString(in.ConditionsVersion) {
		return invalid("conditions_version")
	}
	if in.Objective != "" && !objectives[in.Objective] {
		return invalid("objective")
	}
	if in.MonthlyCapacityCents != nil && (*in.MonthlyCapacityCents <= 0 || *in.MonthlyCapacityCents > maxCapacityCents) {
		return invalid("monthly_capacity_cents")
	}
	if len(in.Conflicts) > maxConflicts {
		return invalid("conflicts")
	}
	for _, c := range in.Conflicts {
		if !versionPattern.MatchString(c.Field) {
			return invalid("conflicts")
		}
	}
	return nil
}

func readinessInputSchema() map[string]any {
	str := map[string]any{"type": "string", "minLength": 1, "maxLength": 64}
	return map[string]any{
		"type": "object",
		"properties": map[string]any{
			"customer_id": str, "manager_id": str, "session_id": str, "trace_id": str,
			"context_version":        map[string]any{"type": "integer", "minimum": 0},
			"contract_id":            str,
			"conditions_version":     str,
			"objective":              map[string]any{"type": "string", "enum": []string{"REDUCE_INSTALLMENT", "PAY_OFF_FASTER"}},
			"objective_confirmed":    map[string]any{"type": "boolean"},
			"monthly_capacity_cents": map[string]any{"type": "integer", "minimum": 1},
			"capacity_confirmed":     map[string]any{"type": "boolean"},
			"conflicts": map[string]any{"type": "array", "maxItems": maxConflicts, "items": map[string]any{
				"type": "object", "properties": map[string]any{"field": str, "blocking": map[string]any{"type": "boolean"}},
			}},
		},
		// "required" is intentionally left to our own validation (INVALID_ARGS).
	}
}

func (d ReadinessDeps) tool() *mcp.Tool {
	return &mcp.Tool{
		Name: ReadinessToolName,
		Description: "Read-only. Applies readiness rules R1..R5 and returns READY, NOT_READY, ERROR or UNSUPPORTED with " +
			"structured blockers. READY means only that a simulation may start, never approval. Requires manager_id linked to customer_id.",
		InputSchema: readinessInputSchema(),
	}
}

// ruleSummary and blockerSummary are log-safe: rule ids, results, types and field names only.
func ruleSummary(rs []readiness.RuleOutcome) string {
	parts := make([]string, 0, len(rs))
	for _, r := range rs {
		parts = append(parts, r.RuleID+":"+string(r.Result))
	}
	return strings.Join(parts, ",")
}

func blockerSummary(bs []readiness.Blocker) string {
	parts := make([]string, 0, len(bs))
	for _, b := range bs {
		rule := "-"
		if b.RuleID != nil {
			rule = *b.RuleID
		}
		parts = append(parts, rule+":"+string(b.Type)+":"+string(b.Resolution))
	}
	return strings.Join(parts, ",")
}

func (d ReadinessDeps) handle(ctx context.Context, req *mcp.CallToolRequest) (result *mcp.CallToolResult, _ error) {
	now := d.Now
	if now == nil {
		now = time.Now
	}
	start := now()
	var in ReadinessInput
	fields := obs.Fields{}
	decision := "n/a"

	logResponse := func(status, code string, extra ...slog.Attr) {
		attrs := append([]slog.Attr{slog.String("authz", decision)}, extra...)
		d.Log.Event("tool.response", ReadinessToolName, status, fields, now().Sub(start), code, attrs...)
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
			in = ReadinessInput{}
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
	d.Log.Event("tool.request", ReadinessToolName, "ok", fields, 0, "")

	if verr := validateReadiness(in); verr != nil {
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

	conv := readiness.Conversation{
		ContractID:           in.ContractID,
		ConditionsVersion:    in.ConditionsVersion,
		Objective:            in.Objective,
		ObjectiveConfirmed:   in.ObjectiveConfirmed,
		MonthlyCapacityCents: in.MonthlyCapacityCents,
		CapacityConfirmed:    in.CapacityConfirmed,
		Conflicts:            in.Conflicts,
	}
	res, err := d.Service.Validate(ctx, in.CustomerID, conv, *in.ContextVersion)
	if err != nil {
		// A contract of another customer, or a customer that vanished, looks like an unauthorized call.
		if errors.Is(err, readiness.ErrContractNotOwned) || errors.Is(err, readiness.ErrCustomerNotFound) {
			decision = string(authz.Deny)
			e := apperror.New(apperror.NotAuthorized, "manager is not authorized for this customer")
			logResponse("error", string(e.Code))
			return ErrorResult(e, fields.TraceID), nil
		}
		ae := apperror.From(err)
		logResponse("error", string(ae.Code))
		return ErrorResult(ae, fields.TraceID), nil
	}
	body, err := json.Marshal(res)
	if err != nil {
		logResponse("error", string(apperror.Internal))
		return ErrorResult(fmt.Errorf("marshal: %w", err), fields.TraceID), nil
	}
	logResponse("ok", "",
		slog.String("readiness_status", string(res.Status)),
		slog.String("rules", ruleSummary(res.Rules)),
		slog.String("blockers", blockerSummary(res.Blockers)),
	)
	return &mcp.CallToolResult{
		Content:           []mcp.Content{&mcp.TextContent{Text: string(body)}},
		StructuredContent: res,
	}, nil
}
