package mcptools

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"strings"
	"testing"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/customer"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/obs"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/simulation"
)

type fakeSimRepo struct {
	facts simulation.Facts
	err   error
}

func (f fakeSimRepo) SimulationFacts(context.Context, string, string) (simulation.Facts, error) {
	return f.facts, f.err
}

// simFacts is the reference case: balance R$ 18.000,00, conditions v1 with the 12 and 24 month scenarios.
func simFacts() simulation.Facts {
	return simulation.Facts{
		JourneySupported:  true,
		Contract:          simulation.Contract{ContractID: "ctr-001", Status: "DELINQUENT", BalanceCents: 1800000, BalanceAsOf: testNow.Add(-time.Hour)},
		ConditionsVersion: "v1",
		Conditions: []simulation.Condition{
			{ConditionID: "cond-A", Label: "Cenario A - 12 meses", TermMonths: 12, ChargesCents: 180000},
			{ConditionID: "cond-B", Label: "Cenario B - 24 meses", TermMonths: 24, ChargesCents: 540000},
		},
	}
}

func simulationHarness(t *testing.T, links fakeLinks, repo fakeSimRepo) harness {
	t.Helper()
	logs := &bytes.Buffer{}
	log := obs.New(logs)
	server := NewServer(
		Deps{Links: links, Service: customer.NewService(fakeRepo{}, fakeClock{testNow}), Log: log, Now: func() time.Time { return testNow }},
		&ReadinessDeps{Links: links, Service: nil, Log: log},
		&SimulationDeps{
			Links:   links,
			Service: simulation.NewService(repo, fakeClock{testNow}, 24*time.Hour),
			Log:     log,
			Now:     func() time.Time { return testNow },
		},
	)
	ct, st := mcp.NewInMemoryTransports()
	ctx := context.Background()
	if _, err := server.Connect(ctx, st, nil); err != nil {
		t.Fatal(err)
	}
	client := mcp.NewClient(&mcp.Implementation{Name: "test-client", Version: "0"}, nil)
	session, err := client.Connect(ctx, ct, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = session.Close() })
	return harness{session: session, logs: logs}
}

func (h harness) callSimulation(t *testing.T, args any) *mcp.CallToolResult {
	t.Helper()
	res, err := h.session.CallTool(context.Background(), &mcp.CallToolParams{Name: SimulationToolName, Arguments: args})
	if err != nil {
		t.Fatalf("protocol error (domain errors must be isError results): %v", err)
	}
	return res
}

func simArgs() map[string]any {
	return map[string]any{
		"customer_id": "cus-001", "manager_id": "mgr-001", "session_id": "sess-1", "trace_id": "tr-demo-0001",
		"context_version": 3, "contract_id": "ctr-001", "conditions_version": "v1",
		"objective": "REDUCE_INSTALLMENT", "monthly_capacity_cents": 120000,
	}
}

func decodeSimulation(t *testing.T, res *mcp.CallToolResult) simulation.Result {
	t.Helper()
	if res.IsError {
		t.Fatalf("unexpected error: %s", textOf(t, res))
	}
	var got simulation.Result
	if err := json.Unmarshal([]byte(textOf(t, res)), &got); err != nil {
		t.Fatal(err)
	}
	return got
}

func TestSimulateRenegotiation_Cus001_Success(t *testing.T) {
	h := simulationHarness(t, linkedOK(), fakeSimRepo{facts: simFacts()})
	res := h.callSimulation(t, simArgs())
	got := decodeSimulation(t, res)
	if got.Status != simulation.Success || got.ContextVersion != 3 || len(got.Scenarios) != 2 || len(got.Errors) != 0 {
		t.Fatalf("got %+v", got)
	}
	a, b := got.Scenarios[0], got.Scenarios[1]
	if a.InstallmentCents != 165000 || a.FitsCapacity || b.InstallmentCents != 97500 || !b.FitsCapacity {
		t.Fatalf("A=%+v B=%+v", a, b)
	}
	checkGolden(t, textOf(t, res), "simulation_success_cus001.golden.json")
}

func TestSimulateRenegotiation_NotLinked_ReturnsNotAuthorized(t *testing.T) {
	h := simulationHarness(t, fakeLinks{linked: map[string]bool{}}, fakeSimRepo{facts: simFacts()})
	res := h.callSimulation(t, simArgs())
	if got := errorCode(t, res); got != "NOT_AUTHORIZED" {
		t.Fatalf("code = %s", got)
	}
	if strings.Contains(textOf(t, res), "installment") || strings.Contains(textOf(t, res), "1800000") {
		t.Error("no simulation data may be returned when unauthorized")
	}
}

func TestSimulateRenegotiation_UnknownCustomer_ReturnsNotAuthorized(t *testing.T) {
	t.Run("not linked", func(t *testing.T) {
		h := simulationHarness(t, linkedOK(), fakeSimRepo{facts: simFacts()})
		if got := errorCode(t, h.callSimulation(t, with(simArgs(), "customer_id", "cus-999"))); got != "NOT_AUTHORIZED" {
			t.Fatalf("code = %s", got)
		}
	})
	t.Run("linked but gone before the facts query", func(t *testing.T) {
		h := simulationHarness(t, linkedOK(), fakeSimRepo{err: simulation.ErrCustomerNotFound})
		if got := errorCode(t, h.callSimulation(t, simArgs())); got != "NOT_AUTHORIZED" {
			t.Fatalf("code = %s", got)
		}
	})
}

func TestSimulateRenegotiation_ContractOfAnotherCustomer_ReturnsNotAuthorized(t *testing.T) {
	h := simulationHarness(t, linkedOK(), fakeSimRepo{err: simulation.ErrContractNotOwned})
	res := h.callSimulation(t, with(simArgs(), "contract_id", "ctr-002"))
	if got := errorCode(t, res); got != "NOT_AUTHORIZED" {
		t.Fatalf("code = %s", got)
	}
	if !strings.Contains(h.logs.String(), `"authz":"deny"`) {
		t.Error("the deny decision must be logged")
	}
}

func TestSimulateRenegotiation_InvalidArgs(t *testing.T) {
	long := strings.Repeat("a", 65)
	tests := []struct {
		name string
		args map[string]any
	}{
		{"missing customer_id", without(simArgs(), "customer_id")},
		{"missing manager_id", without(simArgs(), "manager_id")},
		{"missing session_id", without(simArgs(), "session_id")},
		{"missing trace_id", without(simArgs(), "trace_id")},
		{"missing context_version", without(simArgs(), "context_version")},
		{"negative context_version", with(simArgs(), "context_version", -1)},
		{"missing contract_id", without(simArgs(), "contract_id")},
		{"bad contract_id", with(simArgs(), "contract_id", "a b;DROP")},
		{"missing conditions_version", without(simArgs(), "conditions_version")},
		{"bad conditions_version", with(simArgs(), "conditions_version", "v 1")},
		{"missing objective", without(simArgs(), "objective")},
		{"unknown objective", with(simArgs(), "objective", "GET_RICH")},
		{"missing capacity", without(simArgs(), "monthly_capacity_cents")},
		{"zero capacity", with(simArgs(), "monthly_capacity_cents", 0)},
		{"negative capacity", with(simArgs(), "monthly_capacity_cents", -5)},
		{"fractional capacity", with(simArgs(), "monthly_capacity_cents", 1200.5)},
		{"capacity above 2^53-1", with(simArgs(), "monthly_capacity_cents", int64(9007199254740992))},
		{"capacity as string", with(simArgs(), "monthly_capacity_cents", "1200")},
		{"too long manager_id", with(simArgs(), "manager_id", long)},
		{"sql-ish customer_id", with(simArgs(), "customer_id", "cus-001' OR '1'='1")},
		{"no arguments", map[string]any{}},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			h := simulationHarness(t, linkedOK(), fakeSimRepo{err: errors.New("the database must not be reached")})
			res := h.callSimulation(t, tc.args)
			if got := errorCode(t, res); got != "INVALID_ARGS" {
				t.Fatalf("code = %s", got)
			}
			for _, v := range tc.args {
				if s, ok := v.(string); ok && len(s) > 20 && strings.Contains(textOf(t, res), s) {
					t.Error("error body must not echo caller-supplied values")
				}
			}
		})
	}
}

func TestSimulateRenegotiation_DBFailure_ReturnsInternal(t *testing.T) {
	t.Run("facts query failure", func(t *testing.T) {
		h := simulationHarness(t, linkedOK(), fakeSimRepo{err: errors.New("connection refused")})
		res := h.callSimulation(t, simArgs())
		if got := errorCode(t, res); got != "INTERNAL" {
			t.Fatalf("code = %s", got)
		}
		if strings.Contains(textOf(t, res), "connection refused") {
			t.Error("internal cause leaked")
		}
	})
	t.Run("authorization lookup failure", func(t *testing.T) {
		h := simulationHarness(t, fakeLinks{err: errors.New("db down")}, fakeSimRepo{facts: simFacts()})
		if got := errorCode(t, h.callSimulation(t, simArgs())); got != "INTERNAL" {
			t.Fatalf("code = %s", got)
		}
	})
}

func TestSimulateRenegotiation_MoneyIsIntegerCents(t *testing.T) {
	h := simulationHarness(t, linkedOK(), fakeSimRepo{facts: simFacts()})
	text := textOf(t, h.callSimulation(t, simArgs()))
	dec := json.NewDecoder(strings.NewReader(text))
	dec.UseNumber()
	var raw map[string]any
	if err := dec.Decode(&raw); err != nil {
		t.Fatal(err)
	}
	isInt := func(v any) bool {
		n, ok := v.(json.Number)
		return ok && !strings.ContainsAny(n.String(), ".eE")
	}
	for _, k := range []string{"balance_cents", "monthly_capacity_cents", "context_version"} {
		if !isInt(raw[k]) {
			t.Errorf("%s = %v must be an integer", k, raw[k])
		}
	}
	for _, s := range raw["scenarios"].([]any) {
		m := s.(map[string]any)
		for _, k := range []string{"charges_cents", "total_cents", "installment_cents", "term_months"} {
			if !isInt(m[k]) {
				t.Errorf("scenario %s = %v must be an integer", k, m[k])
			}
		}
	}
}

func TestSimulationLogs_ShareTraceIDAndOmitAmounts(t *testing.T) {
	h := simulationHarness(t, linkedOK(), fakeSimRepo{facts: simFacts()})
	args := with(simArgs(), "monthly_capacity_cents", 987654)
	h.callSimulation(t, args)                                     // SUCCESS
	h.callSimulation(t, with(simArgs(), "manager_id", "mgr-002")) // denied, same trace id

	lines := strings.Split(strings.TrimSpace(h.logs.String()), "\n")
	if len(lines) != 4 {
		t.Fatalf("expected 4 events (request+response x2), got %d:\n%s", len(lines), h.logs.String())
	}
	var events []map[string]any
	for _, l := range lines {
		var e map[string]any
		if err := json.Unmarshal([]byte(l), &e); err != nil {
			t.Fatalf("not JSON: %s", l)
		}
		events = append(events, e)
		if e["trace_id"] != "tr-demo-0001" || e["component"] != "go" || e["session_id"] != "sess-1" || e["step"] != SimulationToolName {
			t.Errorf("bad common fields: %s", l)
		}
	}
	resp := events[1]
	if events[0]["event"] != "tool.request" || resp["event"] != "tool.response" || resp["authz"] != "allow" || resp["status"] != "ok" ||
		resp["simulation_status"] != "SUCCESS" || resp["scenario_count"] != float64(2) ||
		resp["conditions_version"] != "v1" || resp["fits_capacity"] != "cond-A:true,cond-B:true" {
		t.Errorf("first call events: %v / %v", events[0], resp)
	}
	if events[3]["authz"] != "deny" || events[3]["error_code"] != "NOT_AUTHORIZED" || events[3]["status"] != "error" {
		t.Errorf("denied call response event: %v", events[3])
	}
	all := h.logs.String()
	for _, secret := range []string{"987654", "120000", "1800000", "165000", "97500", "2340000", "ctr-001", "REDUCE_INSTALLMENT"} {
		if strings.Contains(all, secret) {
			t.Errorf("log leaks content %q", secret)
		}
	}
}

func TestServer_ListsAllThreeTools(t *testing.T) {
	h := simulationHarness(t, linkedOK(), fakeSimRepo{facts: simFacts()})
	res, err := h.session.ListTools(context.Background(), &mcp.ListToolsParams{})
	if err != nil {
		t.Fatal(err)
	}
	names := map[string]bool{}
	for _, tool := range res.Tools {
		names[tool.Name] = true
	}
	if len(res.Tools) != 3 || !names["get_customer_context"] || !names["validate_decision_readiness"] || !names["simulate_renegotiation"] {
		t.Fatalf("tools: %+v", res.Tools)
	}
}
