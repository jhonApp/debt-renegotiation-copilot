//go:build integration

package repository

import (
	"context"
	"errors"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/authz"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/customer"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/readiness"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/simulation"
)

func newRepo(t *testing.T) *Postgres {
	t.Helper()
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Fatal("DATABASE_URL is required for integration tests (run through scripts/test-go.sh)")
	}
	repo, err := NewPostgres(context.Background(), url, 5*time.Second)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(repo.Close)
	return repo
}

func TestIntegration_LoadContext_Cus001(t *testing.T) {
	svc := customer.NewService(newRepo(t), customer.SystemClock{})
	got, err := svc.GetContext(context.Background(), "cus-001")
	if err != nil {
		t.Fatal(err)
	}
	if got.Customer.CustomerID != "cus-001" || got.Customer.DeclaredMonthlyIncomeCents != 500000 {
		t.Errorf("customer: %+v", got.Customer)
	}
	if len(got.Contracts) != 1 || got.Contracts[0].BalanceCents != 1800000 || len(got.Contracts[0].Debts) != 1 {
		t.Fatalf("contracts: %+v", got.Contracts)
	}
	if got.Contracts[0].Source == "" || got.Contracts[0].BalanceAsOf.IsZero() {
		t.Errorf("missing source/as_of: %+v", got.Contracts[0])
	}
	items := got.Conditions.Items
	if len(items) != 2 || items[0].TermMonths != 12 || items[0].ChargesCents != 180000 || items[1].TermMonths != 24 || items[1].ChargesCents != 540000 {
		t.Errorf("conditions: %+v", items)
	}
}

func TestIntegration_IsLinked_Mgr002Denied(t *testing.T) {
	repo := newRepo(t)
	ctx := context.Background()
	cases := []struct {
		manager, customer string
		want              authz.Decision
	}{
		{"mgr-001", "cus-001", authz.Allow},
		{"mgr-002", "cus-001", authz.Deny},
		{"mgr-001", "cus-999", authz.Deny},
	}
	for _, c := range cases {
		got, err := authz.Check(ctx, repo, c.manager, c.customer)
		if err != nil || got != c.want {
			t.Errorf("%s/%s: got (%s, %v), want %s", c.manager, c.customer, got, err, c.want)
		}
	}
}

func TestIntegration_StaleCustomerCus004(t *testing.T) {
	svc := customer.NewService(newRepo(t), customer.SystemClock{})
	got, err := svc.GetContext(context.Background(), "cus-004")
	if err != nil {
		t.Fatalf("stale data must not be an error: %v", err)
	}
	if age := got.Contracts[0].BalanceAgeSeconds; age < 5*24*3600 {
		t.Errorf("cus-004 balance age = %ds, want at least 5 days", age)
	}
}

func TestIntegration_PoolCannotWrite(t *testing.T) {
	pool, err := pgxpool.New(context.Background(), os.Getenv("DATABASE_URL"))
	if err != nil {
		t.Fatal(err)
	}
	defer pool.Close()
	for _, sql := range []string{
		"UPDATE contracts SET balance_cents = 0",
		"DELETE FROM debts",
		"INSERT INTO managers (manager_id, name) VALUES ('x', 'x')",
	} {
		_, err := pool.Exec(context.Background(), sql)
		if err == nil || !strings.Contains(err.Error(), "permission denied") {
			t.Errorf("%q: expected permission denied, got %v", sql, err)
		}
	}
}

func TestIntegration_ReadinessFacts_Cus001(t *testing.T) {
	f, err := newRepo(t).ReadinessFacts(context.Background(), "cus-001")
	if err != nil {
		t.Fatal(err)
	}
	if !f.JourneySupported || !f.HasActiveConditions || f.ConditionsVersion != "v1" {
		t.Fatalf("facts: %+v", f)
	}
	if len(f.Contracts) != 1 || f.Contracts[0].ContractID != "ctr-001" || f.Contracts[0].Status != "DELINQUENT" {
		t.Fatalf("contracts: %+v", f.Contracts)
	}
	if age := time.Since(f.Contracts[0].BalanceAsOf); age > time.Hour {
		t.Errorf("cus-001 balance should be fresh (run make seed), age %v", age)
	}
}

func TestIntegration_ReadinessFacts_Cus004Stale(t *testing.T) {
	f, err := newRepo(t).ReadinessFacts(context.Background(), "cus-004")
	if err != nil {
		t.Fatal(err)
	}
	if len(f.Contracts) != 1 {
		t.Fatalf("contracts: %+v", f.Contracts)
	}
	if age := time.Since(f.Contracts[0].BalanceAsOf); age < 9*24*time.Hour {
		t.Errorf("cus-004 balance should be about 10 days old, age %v", age)
	}
}

func TestIntegration_ReadinessFacts_Cus005Unsupported(t *testing.T) {
	f, err := newRepo(t).ReadinessFacts(context.Background(), "cus-005")
	if err != nil {
		t.Fatal(err)
	}
	if f.JourneySupported {
		t.Fatalf("cus-005 must have journey_supported=false: %+v", f)
	}
}

func TestIntegration_ReadinessFacts_UnknownCustomer(t *testing.T) {
	if _, err := newRepo(t).ReadinessFacts(context.Background(), "cus-999"); !errors.Is(err, readiness.ErrCustomerNotFound) {
		t.Fatalf("err = %v", err)
	}
}

func TestIntegration_SimulationFacts_Cus001(t *testing.T) {
	f, err := newRepo(t).SimulationFacts(context.Background(), "cus-001", "ctr-001")
	if err != nil {
		t.Fatal(err)
	}
	if !f.JourneySupported || f.Contract.ContractID != "ctr-001" || f.Contract.BalanceCents != 1800000 || f.Contract.Status != "DELINQUENT" {
		t.Fatalf("facts: %+v", f)
	}
	if f.ConditionsVersion != "v1" || len(f.Conditions) != 2 {
		t.Fatalf("conditions: %q %+v", f.ConditionsVersion, f.Conditions)
	}
	a, b := f.Conditions[0], f.Conditions[1]
	if a.ConditionID != "cond-A" || a.TermMonths != 12 || a.ChargesCents != 180000 ||
		b.ConditionID != "cond-B" || b.TermMonths != 24 || b.ChargesCents != 540000 {
		t.Fatalf("conditions must be ordered by term: %+v", f.Conditions)
	}
}

func TestIntegration_SimulationFacts_Cus004Stale(t *testing.T) {
	f, err := newRepo(t).SimulationFacts(context.Background(), "cus-004", "ctr-004")
	if err != nil {
		t.Fatal(err)
	}
	if age := time.Since(f.Contract.BalanceAsOf); age < 9*24*time.Hour {
		t.Errorf("cus-004 balance should be about 10 days old, age %v", age)
	}
}

func TestIntegration_SimulationFacts_ForeignContract(t *testing.T) {
	repo := newRepo(t)
	ctx := context.Background()
	if _, err := repo.SimulationFacts(ctx, "cus-001", "ctr-002"); !errors.Is(err, simulation.ErrContractNotOwned) {
		t.Fatalf("a contract of another customer: err = %v", err)
	}
	if _, err := repo.SimulationFacts(ctx, "cus-001", "ctr-999"); !errors.Is(err, simulation.ErrContractNotOwned) {
		t.Fatalf("an unknown contract: err = %v", err)
	}
	if _, err := repo.SimulationFacts(ctx, "cus-999", "ctr-001"); !errors.Is(err, simulation.ErrCustomerNotFound) {
		t.Fatalf("an unknown customer: err = %v", err)
	}
}
