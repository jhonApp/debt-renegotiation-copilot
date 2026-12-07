package mcptools

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log/slog"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/apperror"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/authz"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/obs"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/simulation"
)

const SimulationToolName = "simulate_renegotiation"

// SimulationService is implemented by simulation.Service.
type SimulationService interface {
	Simulate(ctx context.Context, customerID string, req simulation.Request, contextVersion int) (simulation.Result, error)
}

type SimulationDeps struct {
	Links   authz.LinkChecker
	Service SimulationService
	Log     *obs.Logger
	Now     func() time.Time // defaults to time.Now
}

// Register implements Registrar. A nil receiver registers nothing.
func (d *SimulationDeps) Register(s *mcp.Server) {
	if d != nil {
		s.AddTool(d.tool(), d.handle)
	}
}

// SimulationInput mirrors the tool arguments (spec Section 5).
type SimulationInput struct {
	CustomerID           string `json:"customer_id"`
	ManagerID            string `json:"manager_id"`
	SessionID            string `json:"session_id"`
	TraceID              string `json:"trace_id"`
	ContextVersion       *int   `json:"context_version"`
	ContractID           string `json:"contract_id"`
	ConditionsVersion    string `json:"conditions_version"`
	Objective            string `json:"objective"`
	MonthlyCapacityCents *int64 `json:"monthly_capacity_cents"`
}

func validateSimulation(in SimulationInput) *apperror.Error {
	for _, f := range []struct{ name, value string }{
		{"customer_id", in.CustomerID}, {"manager_id", in.ManagerID},
		{"session_id", in.SessionID}, {"trace_id", in.TraceID}, {"contract_id", in.ContractID},
	} {
		if !idPattern.MatchString(f.value) {
			return invalid(f.name)
		}
	}
	if in.ContextVersion == nil || *in.ContextVersion < 0 {
		return invalid("context_version")
	}
	if !versionPattern.MatchString(in.ConditionsVersion) {
		return invalid("conditions_version")
	}
	if !objectives[in.Objective] {
		return invalid("objective")
	}
	if in.MonthlyCapacityCents == nil || *in.MonthlyCapacityCents <= 0 || *in.MonthlyCapacityCents > maxCapacityCents {
		return invalid("monthly_capacity_cents")
	}
	return nil
}

func simulationInputSchema() map[string]any {
	str := map[string]any{"type": "string", "minLength": 1, "maxLength": 64}
	return map[string]any{
		"type": "object",
		"properties": map[string]any{
			"customer_id": str, "manager_id": str, "session_id": str, "trace_id": str,
			"context_version":        map[string]any{"type": "integer", "minimum": 0},
			"contract_id":            str,
			"conditions_version":     str,
			"objective":              map[string]any{"type": "string", "enum": []string{"REDUCE_INSTALLMENT", "PAY_OFF_FASTER"}},
			"monthly_capacity_cents": map[string]any{"type": "integer", "minimum": 1},
		},
		// "required" is intentionally left to our own validation (INVALID_ARGS).
	}
}

func (d SimulationDeps) tool() *mcp.Tool {
	return &mcp.Tool{
		Name: SimulationToolName,
		Description: "Read-only. Calculates renegotiation scenarios for one contract from the official current conditions, " +
			"in integer cents. Scenarios are simulations only: no contracting, approval or money movement. " +
			"fits_capacity is an indicator, no scenario is excluded. Requires manager_id linked to customer_id.",
		InputSchema: simulationInputSchema(),
	}
}

func (d SimulationDeps) handle(ctx context.Context, req *mcp.CallToolRequest) (result *mcp.CallToolResult, _ error) {
	now := d.Now
	if now == nil {
		now = time.Now
	}
	start := now()
	var in SimulationInput
	fields := obs.Fields{}
	decision := "n/a"

	logResponse := func(status, code string, extra ...slog.Attr) {
		attrs := append([]slog.Attr{slog.String("authz", decision)}, extra...)
		d.Log.Event("tool.response", SimulationToolName, status, fields, now().Sub(start), code, attrs...)
	}
	defer func() {
		if r := recover(); r != nil {
			logResponse("error", string(apperror.Internal))
			result = ErrorResult(apperror.New(apperror.Internal, "internal error"), fields.TraceID)
		}
	}()

	if raw := req.Params.Arguments; len(raw) > 0 {
		if err := json.Unmarshal(raw, &in); err != nil {
			in = SimulationInput{}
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
	d.Log.Event("tool.request", SimulationToolName, "ok", fields, 0, "")

	if verr := validateSimulation(in); verr != nil {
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

	res, err := d.Service.Simulate(ctx, in.CustomerID, simulation.Request{
		ContractID:           in.ContractID,
		ConditionsVersion:    in.ConditionsVersion,
		Objective:            in.Objective,
		MonthlyCapacityCents: *in.MonthlyCapacityCents,
	}, *in.ContextVersion)
	if err != nil {
		// A contract of another customer, or a customer that vanished, looks like an unauthorized call.
		if errors.Is(err, simulation.ErrContractNotOwned) || errors.Is(err, simulation.ErrCustomerNotFound) {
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
	// Log-safe: status, versions, scenario count, fits indicators and error codes; never amounts.
	codes := ""
	for i, e := range res.Errors {
		if i > 0 {
			codes += ","
		}
		codes += e.Code
	}
	fits := ""
	for i, sc := range res.Scenarios {
		if i > 0 {
			fits += ","
		}
		fits += fmt.Sprintf("%s:%t", sc.ConditionID, sc.FitsCapacity)
	}
	logResponse("ok", "",
		slog.String("simulation_status", string(res.Status)),
		slog.String("conditions_version", res.ConditionsVersion),
		slog.Int("scenario_count", len(res.Scenarios)),
		slog.String("fits_capacity", fits),
		slog.String("error_codes", codes),
	)
	return &mcp.CallToolResult{
		Content:           []mcp.Content{&mcp.TextContent{Text: string(body)}},
		StructuredContent: res,
	}, nil
}
