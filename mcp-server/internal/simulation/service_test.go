package simulation

import (
	"context"
	"errors"
	"math"
	"testing"
	"time"
)

type fakeRepo struct {
	facts Facts
	err   error
}

func (f fakeRepo) SimulationFacts(context.Context, string, string) (Facts, error) {
	return f.facts, f.err
}

type fixedClock struct{ t time.Time }

func (c fixedClock) Now() time.Time { return c.t }

var (
	now    = time.Date(2026, 12, 7, 12, 0, 0, 0, time.UTC)
	maxAge = 24 * time.Hour
)

func conditionA() Condition {
	return Condition{ConditionID: "cond-A", Label: "Cenario A - 12 meses", TermMonths: 12, ChargesCents: 180000}
}
func conditionB() Condition {
	return Condition{ConditionID: "cond-B", Label: "Cenario B - 24 meses", TermMonths: 24, ChargesCents: 540000}
}

// goodFacts is the reference case: supported journey, fresh balance of R$ 18.000,00, conditions v1.
func goodFacts() Facts {
	return Facts{
		JourneySupported:  true,
		Contract:          Contract{ContractID: "ctr-001", Status: "DELINQUENT", BalanceCents: 1800000, BalanceAsOf: now.Add(-time.Hour)},
		ConditionsVersion: "v1",
		Conditions:        []Condition{conditionA(), conditionB()},
	}
}

func goodRequest() Request {
	return Request{ContractID: "ctr-001", ConditionsVersion: "v1", Objective: "REDUCE_INSTALLMENT", MonthlyCapacityCents: 120000}
}

func simulate(t *testing.T, f Facts, req Request) Result {
	t.Helper()
	r, err := NewService(fakeRepo{facts: f}, fixedClock{now}, maxAge).Simulate(context.Background(), "cus-001", req, 4)
	if err != nil {
		t.Fatalf("Simulate: %v", err)
	}
	return r
}

func errorCodes(r Result) []string {
	var out []string
	for _, e := range r.Errors {
		out = append(out, e.Code)
	}
	return out
}

func TestService_Simulate_ReferenceCaseSuccess(t *testing.T) {
	r := simulate(t, goodFacts(), goodRequest())
	if r.Status != Success || r.ContextVersion != 4 || r.SchemaVersion != "1" || r.ContractID != "ctr-001" ||
		r.Objective != "REDUCE_INSTALLMENT" || r.BalanceCents != 1800000 || r.MonthlyCapacityCents != 120000 {
		t.Fatalf("envelope: %+v", r)
	}
	if r.CurrentConditionsVersion == nil || *r.CurrentConditionsVersion != "v1" || r.ConditionsVersion != "v1" {
		t.Fatalf("versions: %+v", r)
	}
	if len(r.Scenarios) != 2 || len(r.Errors) != 0 {
		t.Fatalf("scenarios/errors: %+v", r)
	}
	a, b := r.Scenarios[0], r.Scenarios[1]
	if a.InstallmentCents != 165000 || a.TotalCents != 1980000 || a.FitsCapacity ||
		b.InstallmentCents != 97500 || b.TotalCents != 2340000 || !b.FitsCapacity {
		t.Fatalf("A=%+v B=%+v", a, b)
	}
}

func TestService_Simulate_NoScenarioExcludedByCapacity(t *testing.T) {
	req := goodRequest()
	req.MonthlyCapacityCents = 1 // nothing fits
	r := simulate(t, goodFacts(), req)
	if r.Status != Success || len(r.Scenarios) != 2 {
		t.Fatalf("a scenario that does not fit must still be returned: %+v", r)
	}
	for _, s := range r.Scenarios {
		if s.FitsCapacity {
			t.Fatalf("%s must not fit: %+v", s.ConditionID, s)
		}
	}
}

func TestService_Simulate_StaleConditionsVersion(t *testing.T) {
	req := goodRequest()
	req.ConditionsVersion = "v0"
	r := simulate(t, goodFacts(), req)
	if r.Status != StaleContext || len(r.Scenarios) != 0 || len(r.Errors) != 0 {
		t.Fatalf("got %+v", r)
	}
	if r.ConditionsVersion != "v0" || r.CurrentConditionsVersion == nil || *r.CurrentConditionsVersion != "v1" {
		t.Fatalf("the caller's version and the current one must both be returned: %+v", r)
	}
}

func TestService_Simulate_ErrorCases(t *testing.T) {
	tests := []struct {
		name   string
		mutate func(*Facts)
		want   []string
	}{
		{"settled contract", func(f *Facts) { f.Contract.Status = "SETTLED" }, []string{ErrContractSettled}},
		{"unsupported journey", func(f *Facts) { f.JourneySupported = false }, []string{ErrJourneyUnsupported}},
		{"balance older than the limit", func(f *Facts) { f.Contract.BalanceAsOf = now.Add(-maxAge - time.Second) }, []string{ErrBalanceStale}},
		{"ten days old", func(f *Facts) { f.Contract.BalanceAsOf = now.Add(-240 * time.Hour) }, []string{ErrBalanceStale}},
		{"several failures are all reported", func(f *Facts) {
			f.JourneySupported = false
			f.Contract.Status = "SETTLED"
			f.Contract.BalanceAsOf = now.Add(-240 * time.Hour)
		}, []string{ErrJourneyUnsupported, ErrContractSettled, ErrBalanceStale}},
		{"amounts overflow int64", func(f *Facts) { f.Contract.BalanceCents = math.MaxInt64 }, []string{ErrCalculationOverflow}},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			f := goodFacts()
			tc.mutate(&f)
			r := simulate(t, f, goodRequest())
			if r.Status != Error || len(r.Scenarios) != 0 {
				t.Fatalf("got %+v", r)
			}
			got := errorCodes(r)
			if len(got) != len(tc.want) {
				t.Fatalf("codes = %v, want %v", got, tc.want)
			}
			for i := range got {
				if got[i] != tc.want[i] {
					t.Fatalf("codes = %v, want %v", got, tc.want)
				}
			}
		})
	}
}

func TestService_Simulate_BalanceAgeBoundary(t *testing.T) {
	for _, tc := range []struct {
		age   time.Duration
		stale bool
	}{{maxAge, false}, {maxAge + 500*time.Millisecond, false}, {maxAge + time.Second, true}, {-time.Hour, false}} {
		f := goodFacts()
		f.Contract.BalanceAsOf = now.Add(-tc.age)
		if r := simulate(t, f, goodRequest()); (r.Status == Error) != tc.stale {
			t.Fatalf("age %v: status %s, want stale=%v", tc.age, r.Status, tc.stale)
		}
	}
}

func TestService_Simulate_StatusPrecedence(t *testing.T) {
	t.Run("error beats stale context", func(t *testing.T) {
		f := goodFacts()
		f.JourneySupported = false
		req := goodRequest()
		req.ConditionsVersion = "v0"
		if r := simulate(t, f, req); r.Status != Error {
			t.Fatalf("status = %s", r.Status)
		}
	})
	t.Run("stale context beats no scenarios for a zero balance", func(t *testing.T) {
		f := goodFacts()
		f.Contract.BalanceCents = 0
		req := goodRequest()
		req.ConditionsVersion = "v0"
		if r := simulate(t, f, req); r.Status != StaleContext {
			t.Fatalf("status = %s", r.Status)
		}
	})
	t.Run("a matching version with a zero balance has no scenarios", func(t *testing.T) {
		f := goodFacts()
		f.Contract.BalanceCents = 0
		if r := simulate(t, f, goodRequest()); r.Status != NoScenarios {
			t.Fatalf("status = %s", r.Status)
		}
	})
}

func TestService_Simulate_NoScenarios(t *testing.T) {
	t.Run("no condition valid now", func(t *testing.T) {
		f := goodFacts()
		f.ConditionsVersion = ""
		f.Conditions = nil
		r := simulate(t, f, goodRequest())
		if r.Status != NoScenarios || len(r.Scenarios) != 0 || r.CurrentConditionsVersion != nil {
			t.Fatalf("got %+v", r)
		}
	})
	t.Run("zero balance", func(t *testing.T) {
		f := goodFacts()
		f.Contract.BalanceCents = 0
		r := simulate(t, f, goodRequest())
		if r.Status != NoScenarios || len(r.Scenarios) != 0 || r.CurrentConditionsVersion == nil {
			t.Fatalf("got %+v", r)
		}
	})
}

func TestService_Simulate_PropagatesRepositoryErrors(t *testing.T) {
	boom := errors.New("db down")
	for _, tc := range []struct {
		name string
		err  error
	}{
		{"infrastructure", boom}, {"customer not found", ErrCustomerNotFound}, {"contract not owned", ErrContractNotOwned},
	} {
		t.Run(tc.name, func(t *testing.T) {
			_, err := NewService(fakeRepo{err: tc.err}, fixedClock{now}, maxAge).Simulate(context.Background(), "cus-001", goodRequest(), 0)
			if !errors.Is(err, tc.err) {
				t.Fatalf("err = %v", err)
			}
		})
	}
}

func TestService_Simulate_InvalidConditionFromDatabaseIsAnError(t *testing.T) {
	f := goodFacts()
	f.Conditions = []Condition{{ConditionID: "cond-X", TermMonths: 0}}
	_, err := NewService(fakeRepo{facts: f}, fixedClock{now}, maxAge).Simulate(context.Background(), "cus-001", goodRequest(), 0)
	if !errors.Is(err, ErrInvalidCondition) {
		t.Fatalf("err = %v", err)
	}
}
