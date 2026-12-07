package mcptools

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/customer"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/obs"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/readiness"
)

type fakeFactsRepo struct {
	facts readiness.Facts
	err   error
}

func (f fakeFactsRepo) ReadinessFacts(context.Context, string) (readiness.Facts, error) {
	return f.facts, f.err
}

// readyFacts: supported journey, one contract with a balance one hour old, conditions v1 in force.
func readyFacts() readiness.Facts {
	return readiness.Facts{
		JourneySupported:    true,
		Contracts:           []readiness.ContractFact{{ContractID: "ctr-001", Status: "DELINQUENT", BalanceAsOf: testNow.Add(-time.Hour)}},
		HasActiveConditions: true,
		ConditionsVersion:   "v1",
	}
}

func readinessHarness(t *testing.T, links fakeLinks, repo fakeFactsRepo) harness {
	t.Helper()
	logs := &bytes.Buffer{}
	log := obs.New(logs)
	server := NewServer(
		Deps{Links: links, Service: customer.NewService(fakeRepo{}, fakeClock{testNow}), Log: log, Now: func() time.Time { return testNow }},
		&ReadinessDeps{
			Links:   links,
			Service: readiness.NewService(repo, fakeClock{testNow}, 24*time.Hour),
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

func (h harness) callReadiness(t *testing.T, args any) *mcp.CallToolResult {
	t.Helper()
	res, err := h.session.CallTool(context.Background(), &mcp.CallToolParams{Name: ReadinessToolName, Arguments: args})
	if err != nil {
		t.Fatalf("protocol error (domain errors must be isError results): %v", err)
	}
	return res
}

func readyArgs() map[string]any {
	return map[string]any{
		"customer_id": "cus-001", "manager_id": "mgr-001", "session_id": "sess-1", "trace_id": "tr-demo-0001",
		"context_version": 3, "conditions_version": "v1",
		"objective": "REDUCE_INSTALLMENT", "objective_confirmed": true,
		"monthly_capacity_cents": 120000, "capacity_confirmed": true,
		"conflicts": []any{},
	}
}

func decodeResult(t *testing.T, res *mcp.CallToolResult) readiness.Result {
	t.Helper()
	if res.IsError {
		t.Fatalf("unexpected error: %s", textOf(t, res))
	}
	var got readiness.Result
	if err := json.Unmarshal([]byte(textOf(t, res)), &got); err != nil {
		t.Fatal(err)
	}
	return got
}

func checkGolden(t *testing.T, text, name string) {
	t.Helper()
	var pretty bytes.Buffer
	if err := json.Indent(&pretty, []byte(text), "", "  "); err != nil {
		t.Fatal(err)
	}
	golden := filepath.Join("testdata", name)
	if os.Getenv("GOLDEN_UPDATE") == "1" {
		if err := os.WriteFile(golden, append(pretty.Bytes(), '\n'), 0o644); err != nil {
			t.Fatal(err)
		}
	}
	want, err := os.ReadFile(golden)
	if err != nil {
		t.Fatal(err)
	}
	if strings.TrimSpace(string(want)) != strings.TrimSpace(pretty.String()) {
		t.Errorf("response differs from golden file %s:\n%s", golden, pretty.String())
	}
}

func TestValidateReadiness_Cus001_Ready(t *testing.T) {
	h := readinessHarness(t, linkedOK(), fakeFactsRepo{facts: readyFacts()})
	res := h.callReadiness(t, readyArgs())
	got := decodeResult(t, res)
	if got.Status != readiness.Ready || got.ContextVersion != 3 || got.ResolvedContractID == nil || *got.ResolvedContractID != "ctr-001" {
		t.Fatalf("got %+v", got)
	}
	if len(got.Rules) != 5 || len(got.Blockers) != 0 || len(got.Errors) != 0 {
		t.Fatalf("got %+v", got)
	}
	checkGolden(t, textOf(t, res), "readiness_ready_cus001.golden.json")
}

func TestValidateReadiness_Cus002_MissingCapacity(t *testing.T) {
	h := readinessHarness(t, fakeLinks{linked: map[string]bool{"mgr-001|cus-002": true}}, fakeFactsRepo{facts: readyFacts()})
	args := readyArgs()
	args["customer_id"] = "cus-002"
	delete(args, "monthly_capacity_cents")
	args["capacity_confirmed"] = false
	res := h.callReadiness(t, args)
	got := decodeResult(t, res)
	if got.Status != readiness.NotReady || len(got.Blockers) != 1 {
		t.Fatalf("got %+v", got)
	}
	b := got.Blockers[0]
	if b.RuleID == nil || *b.RuleID != "R5" || b.Field != "monthly_payment_capacity" || b.Type != readiness.MissingField ||
		b.Resolution != readiness.AskCustomer || b.Detail != readiness.DetailMissing {
		t.Fatalf("blocker = %+v", b)
	}
	checkGolden(t, textOf(t, res), "readiness_notready_cus002.golden.json")
}

func TestValidateReadiness_NotLinked_ReturnsNotAuthorized(t *testing.T) {
	h := readinessHarness(t, fakeLinks{linked: map[string]bool{}}, fakeFactsRepo{facts: readyFacts()})
	res := h.callReadiness(t, readyArgs())
	if got := errorCode(t, res); got != "NOT_AUTHORIZED" {
		t.Fatalf("code = %s", got)
	}
	if strings.Contains(textOf(t, res), "READY") || strings.Contains(textOf(t, res), "ctr-001") {
		t.Error("no readiness data may be returned when unauthorized")
	}
}

func TestValidateReadiness_UnknownCustomer_ReturnsNotAuthorized(t *testing.T) {
	t.Run("not linked", func(t *testing.T) {
		h := readinessHarness(t, linkedOK(), fakeFactsRepo{facts: readyFacts()})
		args := readyArgs()
		args["customer_id"] = "cus-999"
		if got := errorCode(t, h.callReadiness(t, args)); got != "NOT_AUTHORIZED" {
			t.Fatalf("an unknown customer must look like an unlinked one, got %s", got)
		}
	})
	t.Run("linked but gone before the facts query", func(t *testing.T) {
		h := readinessHarness(t, linkedOK(), fakeFactsRepo{err: readiness.ErrCustomerNotFound})
		if got := errorCode(t, h.callReadiness(t, readyArgs())); got != "NOT_AUTHORIZED" {
			t.Fatalf("code = %s", got)
		}
	})
}

func TestValidateReadiness_ContractOfAnotherCustomer_ReturnsNotAuthorized(t *testing.T) {
	h := readinessHarness(t, linkedOK(), fakeFactsRepo{facts: readyFacts()})
	args := readyArgs()
	args["contract_id"] = "ctr-002"
	res := h.callReadiness(t, args)
	if got := errorCode(t, res); got != "NOT_AUTHORIZED" {
		t.Fatalf("code = %s", got)
	}
	if !strings.Contains(h.logs.String(), `"authz":"deny"`) {
		t.Error("the deny decision must be logged")
	}
}

func TestValidateReadiness_InvalidArgs(t *testing.T) {
	long := strings.Repeat("a", 65)
	manyConflicts := make([]any, 21)
	for i := range manyConflicts {
		manyConflicts[i] = map[string]any{"field": "declared_monthly_income", "blocking": true}
	}
	tests := []struct {
		name string
		args map[string]any
	}{
		{"missing customer_id", without(readyArgs(), "customer_id")},
		{"missing manager_id", without(readyArgs(), "manager_id")},
		{"missing session_id", without(readyArgs(), "session_id")},
		{"missing trace_id", without(readyArgs(), "trace_id")},
		{"missing context_version", without(readyArgs(), "context_version")},
		{"negative context_version", with(readyArgs(), "context_version", -1)},
		{"fractional context_version", with(readyArgs(), "context_version", 1.5)},
		{"too long manager_id", with(readyArgs(), "manager_id", long)},
		{"sql-ish customer_id", with(readyArgs(), "customer_id", "cus-001' OR '1'='1")},
		{"bad contract_id", with(readyArgs(), "contract_id", "a b;DROP")},
		{"bad conditions_version", with(readyArgs(), "conditions_version", "v 1")},
		{"unknown objective", with(readyArgs(), "objective", "GET_RICH")},
		{"zero capacity", with(readyArgs(), "monthly_capacity_cents", 0)},
		{"negative capacity", with(readyArgs(), "monthly_capacity_cents", -5)},
		{"fractional capacity", with(readyArgs(), "monthly_capacity_cents", 1200.5)},
		{"capacity above 2^53-1", with(readyArgs(), "monthly_capacity_cents", int64(9007199254740992))},
		{"capacity as string", with(readyArgs(), "monthly_capacity_cents", "1200")},
		{"too many conflicts", with(readyArgs(), "conflicts", manyConflicts)},
		{"conflict with bad field", with(readyArgs(), "conflicts", []any{map[string]any{"field": "a b", "blocking": true}})},
		{"no arguments", map[string]any{}},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			h := readinessHarness(t, linkedOK(), fakeFactsRepo{err: errors.New("the database must not be reached")})
			res := h.callReadiness(t, tc.args)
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

func TestValidateReadiness_DBFailure_ReturnsInternal(t *testing.T) {
	t.Run("facts query failure", func(t *testing.T) {
		h := readinessHarness(t, linkedOK(), fakeFactsRepo{err: errors.New("connection refused")})
		res := h.callReadiness(t, readyArgs())
		if got := errorCode(t, res); got != "INTERNAL" {
			t.Fatalf("code = %s", got)
		}
		if strings.Contains(textOf(t, res), "connection refused") {
			t.Error("internal cause leaked")
		}
	})
	t.Run("authorization lookup failure", func(t *testing.T) {
		h := readinessHarness(t, fakeLinks{err: errors.New("db down")}, fakeFactsRepo{facts: readyFacts()})
		if got := errorCode(t, h.callReadiness(t, readyArgs())); got != "INTERNAL" {
			t.Fatalf("code = %s", got)
		}
	})
}

func TestValidateReadinessLogs_ShareTraceIDAndOmitContent(t *testing.T) {
	h := readinessHarness(t, linkedOK(), fakeFactsRepo{facts: readyFacts()})
	args := readyArgs()
	args["monthly_capacity_cents"] = 987654
	args["conflicts"] = []any{map[string]any{"field": "declared_monthly_income", "blocking": true}}
	h.callReadiness(t, args)                                       // NOT_READY (conflict), allowed
	h.callReadiness(t, with(readyArgs(), "manager_id", "mgr-002")) // denied, same trace id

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
		if e["trace_id"] != "tr-demo-0001" || e["component"] != "go" || e["session_id"] != "sess-1" || e["step"] != ReadinessToolName {
			t.Errorf("bad common fields: %s", l)
		}
	}
	resp := events[1]
	if events[0]["event"] != "tool.request" || resp["event"] != "tool.response" || resp["authz"] != "allow" || resp["status"] != "ok" {
		t.Errorf("first call events: %v / %v", events[0], resp)
	}
	if resp["readiness_status"] != "NOT_READY" || resp["rules"] != "R1:PASS,R2:PASS,R3:PASS,R4:PASS,R5:BLOCK" ||
		resp["blockers"] != "R5:CONTRADICTION:ASK_CUSTOMER" {
		t.Errorf("rule ids and blocker codes missing from the response event: %v", resp)
	}
	if events[3]["authz"] != "deny" || events[3]["error_code"] != "NOT_AUTHORIZED" || events[3]["status"] != "error" {
		t.Errorf("denied call response event: %v", events[3])
	}
	all := h.logs.String()
	for _, secret := range []string{"987654", "120000", "Ana", "REDUCE_INSTALLMENT", "ctr-001"} {
		if strings.Contains(all, secret) {
			t.Errorf("log leaks content %q", secret)
		}
	}
}

func TestServer_ListsBothTools(t *testing.T) {
	h := readinessHarness(t, linkedOK(), fakeFactsRepo{facts: readyFacts()})
	res, err := h.session.ListTools(context.Background(), &mcp.ListToolsParams{})
	if err != nil {
		t.Fatal(err)
	}
	names := map[string]bool{}
	for _, tool := range res.Tools {
		names[tool.Name] = true
	}
	if len(res.Tools) != 2 || !names["get_customer_context"] || !names["validate_decision_readiness"] {
		t.Fatalf("tools: %+v", res.Tools)
	}
}
