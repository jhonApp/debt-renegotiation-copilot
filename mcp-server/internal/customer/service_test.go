package customer

import (
	"context"
	"errors"
	"testing"
	"time"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/apperror"
)

type fixedClock struct{ t time.Time }

func (c fixedClock) Now() time.Time { return c.t }

type fakeRepo struct {
	snap Snapshot
	err  error
}

func (f fakeRepo) LoadContext(context.Context, string) (Snapshot, error) { return f.snap, f.err }

var now = time.Date(2026, 12, 7, 12, 0, 0, 0, time.UTC)

func snapshot(balanceAsOf time.Time) Snapshot {
	return Snapshot{
		Profile: Profile{CustomerID: "cus-001", Name: "Ana Exemplo Souza", Segment: "varejo",
			DeclaredMonthlyIncomeCents: 500000, IncomeAsOf: now.Add(-time.Hour), JourneySupported: true, Source: "cadastro-ficticio"},
		Contracts: []Contract{{
			ContractID: "ctr-001", Product: "Emprestimo pessoal", Status: "DELINQUENT",
			BalanceCents: 1800000, BalanceAsOf: balanceAsOf, Source: "core-banking-ficticio",
			Debts: []Debt{{DebtID: "dbt-001", AmountCents: 1800000, DaysOverdue: 45, AsOf: balanceAsOf}},
		}},
		Conditions: []Condition{
			{ConditionID: "cond-A", ConditionsVersion: "v1", Label: "A", TermMonths: 12, ChargesCents: 180000, ValidFrom: time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC), Source: "politica-ficticia"},
			{ConditionID: "cond-B", ConditionsVersion: "v1", Label: "B", TermMonths: 24, ChargesCents: 540000, ValidFrom: time.Date(2026, 1, 1, 0, 0, 0, 0, time.UTC), Source: "politica-ficticia"},
		},
	}
}

func TestService_GetContext_AssemblesContext(t *testing.T) {
	svc := NewService(fakeRepo{snap: snapshot(now.Add(-time.Hour))}, fixedClock{now})
	got, err := svc.GetContext(context.Background(), "cus-001")
	if err != nil {
		t.Fatal(err)
	}
	if got.SchemaVersion != "1" || !got.RetrievedAt.Equal(now) {
		t.Errorf("header: %+v", got)
	}
	if got.Customer.IncomeAgeSeconds != 3600 || got.Customer.DeclaredMonthlyIncomeCents != 500000 || got.Customer.Source == "" {
		t.Errorf("customer: %+v", got.Customer)
	}
	if len(got.Contracts) != 1 || got.Contracts[0].BalanceCents != 1800000 || got.Contracts[0].BalanceAgeSeconds != 3600 || got.Contracts[0].Source == "" {
		t.Fatalf("contracts: %+v", got.Contracts)
	}
	if d := got.Contracts[0].Debts; len(d) != 1 || d[0].AmountCents != 1800000 || d[0].AgeSeconds != 3600 {
		t.Errorf("debts: %+v", d)
	}
	if c := got.Conditions; c.ConditionsVersion != "v1" || len(c.Items) != 2 || c.Items[0].TermMonths != 12 || c.Items[1].ChargesCents != 540000 {
		t.Errorf("conditions: %+v", c)
	}
}

func TestService_GetContext_StaleDataReportsAgeWithoutError(t *testing.T) {
	tenDays := 10 * 24 * time.Hour
	svc := NewService(fakeRepo{snap: snapshot(now.Add(-tenDays))}, fixedClock{now})
	got, err := svc.GetContext(context.Background(), "cus-004")
	if err != nil {
		t.Fatalf("stale data must not be an error: %v", err)
	}
	if got.Contracts[0].BalanceAgeSeconds != int64(tenDays/time.Second) {
		t.Errorf("age = %d", got.Contracts[0].BalanceAgeSeconds)
	}
}

func TestService_GetContext_FutureTimestampAgeIsZero(t *testing.T) {
	svc := NewService(fakeRepo{snap: snapshot(now.Add(time.Hour))}, fixedClock{now})
	got, _ := svc.GetContext(context.Background(), "cus-001")
	if got.Contracts[0].BalanceAgeSeconds != 0 {
		t.Errorf("age = %d", got.Contracts[0].BalanceAgeSeconds)
	}
}

func TestService_GetContext_ErrorMapping(t *testing.T) {
	tests := []struct {
		name string
		err  error
		want apperror.Code
	}{
		{"not found", ErrNotFound, apperror.NotFound},
		{"database failure", errors.New("connection refused"), apperror.Internal},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			_, err := NewService(fakeRepo{err: tc.err}, fixedClock{now}).GetContext(context.Background(), "cus-001")
			if got := apperror.From(err).Code; got != tc.want {
				t.Fatalf("code = %s, want %s", got, tc.want)
			}
		})
	}
}
