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
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/repository"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/simulation"
)

// simulationRealHarness wires the real repository (role mcp_ro) and the real clock to the three tools.
func simulationRealHarness(t *testing.T) harness {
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
		&SimulationDeps{Links: repo, Service: simulation.NewService(repo, customer.SystemClock{}, 24*time.Hour), Log: log},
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

func seedSimArgs(customerID, contractID string) map[string]any {
	return with(with(simArgs(), "customer_id", customerID), "contract_id", contractID)
}

func TestIntegration_Simulation_Cus001Success(t *testing.T) {
	got := decodeSimulation(t, simulationRealHarness(t).callSimulation(t, seedSimArgs("cus-001", "ctr-001")))
	if got.Status != simulation.Success || len(got.Scenarios) != 2 || got.BalanceCents != 1800000 {
		t.Fatalf("got %+v (run make seed if the balance is older than 24h)", got)
	}
	a, b := got.Scenarios[0], got.Scenarios[1]
	if a.InstallmentCents != 165000 || a.TotalCents != 1980000 || a.FitsCapacity ||
		b.InstallmentCents != 97500 || b.TotalCents != 2340000 || !b.FitsCapacity {
		t.Fatalf("A=%+v B=%+v", a, b)
	}
}

func TestIntegration_Simulation_StaleConditionsVersion(t *testing.T) {
	got := decodeSimulation(t, simulationRealHarness(t).callSimulation(t, with(seedSimArgs("cus-001", "ctr-001"), "conditions_version", "v0")))
	if got.Status != simulation.StaleContext || len(got.Scenarios) != 0 || got.CurrentConditionsVersion == nil || *got.CurrentConditionsVersion != "v1" {
		t.Fatalf("got %+v", got)
	}
}

func TestIntegration_Simulation_Cus004StaleBalance(t *testing.T) {
	got := decodeSimulation(t, simulationRealHarness(t).callSimulation(t, seedSimArgs("cus-004", "ctr-004")))
	if got.Status != simulation.Error || len(got.Scenarios) != 0 || len(got.Errors) != 1 || got.Errors[0].Code != simulation.ErrBalanceStale {
		t.Fatalf("got %+v", got)
	}
}

func TestIntegration_Simulation_Cus005Unsupported(t *testing.T) {
	got := decodeSimulation(t, simulationRealHarness(t).callSimulation(t, seedSimArgs("cus-005", "ctr-005")))
	if got.Status != simulation.Error || len(got.Scenarios) != 0 {
		t.Fatalf("got %+v", got)
	}
	found := false
	for _, e := range got.Errors {
		found = found || e.Code == simulation.ErrJourneyUnsupported
	}
	if !found {
		t.Fatalf("JOURNEY_UNSUPPORTED missing: %+v", got.Errors)
	}
}

func TestIntegration_Simulation_Mgr002Denied(t *testing.T) {
	res := simulationRealHarness(t).callSimulation(t, with(seedSimArgs("cus-001", "ctr-001"), "manager_id", "mgr-002"))
	if got := errorCode(t, res); got != "NOT_AUTHORIZED" {
		t.Fatalf("code = %s", got)
	}
	if strings.Contains(textOf(t, res), "installment") {
		t.Error("no simulation data may be returned to an unlinked manager")
	}
}
