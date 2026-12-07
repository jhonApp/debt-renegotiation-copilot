//go:build integration

package mcptools

import (
	"bytes"
	"context"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/customer"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/obs"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/readiness"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/repository"
)

// realHarness wires the real repository (role mcp_ro) and the real clock to the MCP tools,
// so the seed scenarios of PRD section 7 run through the whole Go stack.
func realHarness(t *testing.T) harness {
	t.Helper()
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Fatal("DATABASE_URL is required for integration tests (run through scripts/test-go.sh)")
	}
	repo, err := repository.NewPostgres(context.Background(), url, 5*time.Second)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(repo.Close)

	logs := &bytes.Buffer{}
	log := obs.New(logs)
	server := NewServer(
		Deps{Links: repo, Service: customer.NewService(repo, customer.SystemClock{}), Log: log},
		&ReadinessDeps{Links: repo, Service: readiness.NewService(repo, customer.SystemClock{}, 24*time.Hour), Log: log},
	)
	ct, st := mcp.NewInMemoryTransports()
	if _, err := server.Connect(context.Background(), st, nil); err != nil {
		t.Fatal(err)
	}
	client := mcp.NewClient(&mcp.Implementation{Name: "it-client", Version: "0"}, nil)
	session, err := client.Connect(context.Background(), ct, nil)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = session.Close() })
	return harness{session: session, logs: logs}
}

func seedArgs(customerID string) map[string]any {
	args := readyArgs()
	args["customer_id"] = customerID
	return args
}

func blockerFor(r readiness.Result, rule, field string) *readiness.Blocker {
	for i := range r.Blockers {
		if r.Blockers[i].RuleID != nil && *r.Blockers[i].RuleID == rule && r.Blockers[i].Field == field {
			return &r.Blockers[i]
		}
	}
	return nil
}

func TestIntegration_Readiness_Cus001Ready(t *testing.T) {
	got := decodeResult(t, realHarness(t).callReadiness(t, seedArgs("cus-001")))
	if got.Status != readiness.Ready || got.ResolvedContractID == nil || *got.ResolvedContractID != "ctr-001" || len(got.Blockers) != 0 {
		t.Fatalf("got %+v (run make seed if the balance is older than 24h)", got)
	}
}

func TestIntegration_Readiness_Cus002MissingCapacity(t *testing.T) {
	args := seedArgs("cus-002")
	delete(args, "monthly_capacity_cents")
	args["capacity_confirmed"] = false
	got := decodeResult(t, realHarness(t).callReadiness(t, args))
	b := blockerFor(got, "R5", "monthly_payment_capacity")
	if got.Status != readiness.NotReady || b == nil || b.Type != readiness.MissingField || b.Resolution != readiness.AskCustomer {
		t.Fatalf("got %+v", got)
	}
}

func TestIntegration_Readiness_Cus003IncomeConflict(t *testing.T) {
	args := seedArgs("cus-003")
	args["conflicts"] = []any{map[string]any{"field": "declared_monthly_income", "blocking": true}}
	got := decodeResult(t, realHarness(t).callReadiness(t, args))
	b := blockerFor(got, "R5", "declared_monthly_income")
	if got.Status != readiness.NotReady || b == nil || b.Type != readiness.Contradiction || b.Resolution != readiness.AskCustomer {
		t.Fatalf("got %+v", got)
	}
}

func TestIntegration_Readiness_Cus004StaleBalance(t *testing.T) {
	got := decodeResult(t, realHarness(t).callReadiness(t, seedArgs("cus-004")))
	b := blockerFor(got, "R2", "balance")
	if got.Status != readiness.NotReady || b == nil || b.Type != readiness.StaleData || b.Resolution != readiness.RefreshSystem {
		t.Fatalf("got %+v", got)
	}
}

func TestIntegration_Readiness_Cus005Unsupported(t *testing.T) {
	got := decodeResult(t, realHarness(t).callReadiness(t, seedArgs("cus-005")))
	if got.Status != readiness.Unsupported || len(got.Blockers) != 0 || got.ResolvedContractID != nil {
		t.Fatalf("got %+v", got)
	}
}

func TestIntegration_Readiness_Mgr002Denied(t *testing.T) {
	args := seedArgs("cus-001")
	args["manager_id"] = "mgr-002"
	res := realHarness(t).callReadiness(t, args)
	if got := errorCode(t, res); got != "NOT_AUTHORIZED" {
		t.Fatalf("code = %s", got)
	}
	if strings.Contains(textOf(t, res), "READY") {
		t.Error("no readiness data may be returned to an unlinked manager")
	}
}
