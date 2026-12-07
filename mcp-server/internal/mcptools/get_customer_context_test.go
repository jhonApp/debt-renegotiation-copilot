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

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/apperror"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/customer"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/obs"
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

// ---- handler tests through a real in-memory MCP client/server pair ----

var testNow = time.Date(2026, 12, 7, 12, 0, 0, 0, time.UTC)

type fakeClock struct{ t time.Time }

func (c fakeClock) Now() time.Time { return c.t }

type fakeLinks struct {
	linked map[string]bool // "manager|customer"
	err    error
}

func (f fakeLinks) IsLinked(_ context.Context, m, c string) (bool, error) {
	return f.linked[m+"|"+c], f.err
}

type fakeRepo struct{ err error }

func (f fakeRepo) LoadContext(context.Context, string) (customer.Snapshot, error) {
	if f.err != nil {
		return customer.Snapshot{}, f.err
	}
	asOf := testNow.Add(-time.Hour)
	valid := time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC)
	return customer.Snapshot{
		Profile: customer.Profile{CustomerID: "cus-001", Name: "Ana Exemplo Souza", Segment: "varejo",
			DeclaredMonthlyIncomeCents: 500000, IncomeAsOf: asOf, JourneySupported: true, Source: "cadastro-ficticio"},
		Contracts: []customer.Contract{{
			ContractID: "ctr-001", Product: "Emprestimo pessoal", Status: "DELINQUENT",
			BalanceCents: 1800000, BalanceAsOf: asOf, Source: "core-banking-ficticio",
			Debts: []customer.Debt{{DebtID: "dbt-001", AmountCents: 1800000, DaysOverdue: 45, AsOf: asOf}},
		}},
		Conditions: []customer.Condition{
			{ConditionID: "cond-A", ConditionsVersion: "v1", Label: "Cenario A - 12 meses", TermMonths: 12, ChargesCents: 180000, ValidFrom: valid, Source: "politica-ficticia"},
			{ConditionID: "cond-B", ConditionsVersion: "v1", Label: "Cenario B - 24 meses", TermMonths: 24, ChargesCents: 540000, ValidFrom: valid, Source: "politica-ficticia"},
		},
	}, nil
}

type harness struct {
	session *mcp.ClientSession
	logs    *bytes.Buffer
}

func newHarness(t *testing.T, links fakeLinks, repo fakeRepo) harness {
	t.Helper()
	logs := &bytes.Buffer{}
	svc := customer.NewService(repo, fakeClock{testNow})
	server := NewServer(Deps{Links: links, Service: svc, Log: obs.New(logs), Now: func() time.Time { return testNow }})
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

func linkedOK() fakeLinks { return fakeLinks{linked: map[string]bool{"mgr-001|cus-001": true}} }

func validArgs() map[string]any {
	return map[string]any{"customer_id": "cus-001", "manager_id": "mgr-001", "session_id": "sess-1", "trace_id": "tr-demo-0001"}
}

func (h harness) call(t *testing.T, args any) *mcp.CallToolResult {
	t.Helper()
	res, err := h.session.CallTool(context.Background(), &mcp.CallToolParams{Name: ToolName, Arguments: args})
	if err != nil {
		t.Fatalf("protocol error (domain errors must be isError results): %v", err)
	}
	return res
}

func textOf(t *testing.T, res *mcp.CallToolResult) string {
	t.Helper()
	if len(res.Content) != 1 {
		t.Fatalf("content items = %d", len(res.Content))
	}
	tc, ok := res.Content[0].(*mcp.TextContent)
	if !ok {
		t.Fatalf("content is %T", res.Content[0])
	}
	return tc.Text
}

func errorCode(t *testing.T, res *mcp.CallToolResult) string {
	t.Helper()
	if !res.IsError {
		t.Fatalf("expected isError, got success: %s", textOf(t, res))
	}
	var body ErrorBody
	if err := json.Unmarshal([]byte(textOf(t, res)), &body); err != nil {
		t.Fatal(err)
	}
	return body.ErrorCode
}

func TestGetCustomerContext_Authorized_ReturnsFullContext(t *testing.T) {
	h := newHarness(t, linkedOK(), fakeRepo{})
	res := h.call(t, validArgs())
	if res.IsError {
		t.Fatalf("unexpected error: %s", textOf(t, res))
	}
	var got customer.Response
	if err := json.Unmarshal([]byte(textOf(t, res)), &got); err != nil {
		t.Fatal(err)
	}
	if got.Customer.CustomerID != "cus-001" || got.Customer.Source == "" || got.Customer.IncomeAsOf.IsZero() {
		t.Errorf("customer: %+v", got.Customer)
	}
	if len(got.Contracts) != 1 || got.Contracts[0].Source == "" || got.Contracts[0].BalanceAsOf.IsZero() || len(got.Contracts[0].Debts) != 1 {
		t.Errorf("contracts: %+v", got.Contracts)
	}
	if len(got.Conditions.Items) != 2 || got.Conditions.Items[0].Source == "" {
		t.Errorf("conditions: %+v", got.Conditions)
	}
}

func TestGetCustomerContext_NotLinked_ReturnsNotAuthorized(t *testing.T) {
	h := newHarness(t, fakeLinks{linked: map[string]bool{}}, fakeRepo{})
	res := h.call(t, validArgs())
	if got := errorCode(t, res); got != "NOT_AUTHORIZED" {
		t.Fatalf("code = %s", got)
	}
	if strings.Contains(textOf(t, res), "Ana") || strings.Contains(textOf(t, res), "1800000") {
		t.Error("no customer data may be returned when unauthorized")
	}
}

func TestGetCustomerContext_UnknownCustomer_ReturnsNotAuthorized(t *testing.T) {
	h := newHarness(t, linkedOK(), fakeRepo{})
	args := validArgs()
	args["customer_id"] = "cus-999"
	if got := errorCode(t, h.call(t, args)); got != "NOT_AUTHORIZED" {
		t.Fatalf("an unknown customer must look like an unlinked one, got %s", got)
	}
}

func TestGetCustomerContext_InvalidArgs(t *testing.T) {
	long := strings.Repeat("a", 65)
	tests := []struct {
		name string
		args map[string]any
	}{
		{"missing customer_id", without(validArgs(), "customer_id")},
		{"missing manager_id", without(validArgs(), "manager_id")},
		{"missing session_id", without(validArgs(), "session_id")},
		{"missing trace_id", without(validArgs(), "trace_id")},
		{"empty customer_id", with(validArgs(), "customer_id", "")},
		{"too long manager_id", with(validArgs(), "manager_id", long)},
		{"bad charset session_id", with(validArgs(), "session_id", "a b;DROP")},
		{"sql-ish customer_id", with(validArgs(), "customer_id", "cus-001' OR '1'='1")},
		{"wrong type", with(validArgs(), "trace_id", 42)},
		{"no arguments", map[string]any{}},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			h := newHarness(t, linkedOK(), fakeRepo{})
			res := h.call(t, tc.args)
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

func without(m map[string]any, k string) map[string]any { delete(m, k); return m }
func with(m map[string]any, k string, v any) map[string]any {
	m[k] = v
	return m
}

func TestGetCustomerContext_DBFailure_ReturnsInternal(t *testing.T) {
	t.Run("repository failure", func(t *testing.T) {
		h := newHarness(t, linkedOK(), fakeRepo{err: errors.New("connection refused")})
		res := h.call(t, validArgs())
		if got := errorCode(t, res); got != "INTERNAL" {
			t.Fatalf("code = %s", got)
		}
		if strings.Contains(textOf(t, res), "connection refused") {
			t.Error("internal cause leaked")
		}
	})
	t.Run("authorization lookup failure", func(t *testing.T) {
		h := newHarness(t, fakeLinks{err: errors.New("db down")}, fakeRepo{})
		if got := errorCode(t, h.call(t, validArgs())); got != "INTERNAL" {
			t.Fatalf("code = %s", got)
		}
	})
}

func TestGetCustomerContext_MoneyIsIntegerCents(t *testing.T) {
	h := newHarness(t, linkedOK(), fakeRepo{})
	text := textOf(t, h.call(t, validArgs()))

	// Every JSON number must be an integer literal: no '.', no exponent.
	dec := json.NewDecoder(strings.NewReader(text))
	dec.UseNumber()
	var any map[string]any
	if err := dec.Decode(&any); err != nil {
		t.Fatal(err)
	}
	var walk func(v interface{})
	walk = func(v interface{}) {
		switch x := v.(type) {
		case json.Number:
			if strings.ContainsAny(x.String(), ".eE") {
				t.Errorf("non-integer number %s", x)
			}
		case map[string]interface{}:
			for _, e := range x {
				walk(e)
			}
		case []interface{}:
			for _, e := range x {
				walk(e)
			}
		}
	}
	walk(any)

	var pretty bytes.Buffer
	if err := json.Indent(&pretty, []byte(text), "", "  "); err != nil {
		t.Fatal(err)
	}
	golden := filepath.Join("testdata", "context_cus001.golden.json")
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

func TestToolLogs_ShareTraceIDAndOmitContent(t *testing.T) {
	h := newHarness(t, linkedOK(), fakeRepo{})
	h.call(t, validArgs())
	h.call(t, with(validArgs(), "manager_id", "mgr-002")) // denied call, same trace id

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
		if e["trace_id"] != "tr-demo-0001" || e["component"] != "go" || e["session_id"] != "sess-1" {
			t.Errorf("bad common fields: %s", l)
		}
	}
	if events[0]["event"] != "tool.request" || events[1]["event"] != "tool.response" || events[1]["authz"] != "allow" || events[1]["status"] != "ok" {
		t.Errorf("first call events: %v / %v", events[0], events[1])
	}
	if events[3]["authz"] != "deny" || events[3]["error_code"] != "NOT_AUTHORIZED" || events[3]["status"] != "error" {
		t.Errorf("denied call response event: %v", events[3])
	}
	all := h.logs.String()
	for _, secret := range []string{"Ana Exemplo", "1800000", "500000", "Emprestimo", "cadastro-ficticio"} {
		if strings.Contains(all, secret) {
			t.Errorf("log leaks content %q", secret)
		}
	}
}

func TestServer_ListsOnlyGetCustomerContext(t *testing.T) {
	h := newHarness(t, linkedOK(), fakeRepo{})
	res, err := h.session.ListTools(context.Background(), &mcp.ListToolsParams{})
	if err != nil {
		t.Fatal(err)
	}
	if len(res.Tools) != 1 || res.Tools[0].Name != "get_customer_context" {
		t.Fatalf("tools: %+v", res.Tools)
	}
}
