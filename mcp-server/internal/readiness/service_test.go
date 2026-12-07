package readiness

import (
	"context"
	"errors"
	"testing"
	"time"
)

type fakeRepo struct {
	facts Facts
	err   error
}

func (f fakeRepo) ReadinessFacts(context.Context, string) (Facts, error) { return f.facts, f.err }

type fixedClock struct{ t time.Time }

func (c fixedClock) Now() time.Time { return c.t }

func newSvc(f Facts, err error) *Service {
	return NewService(fakeRepo{facts: f, err: err}, fixedClock{now}, maxAge)
}

func TestService_Validate_HappyPath(t *testing.T) {
	r, err := newSvc(goodFacts(), nil).Validate(context.Background(), "cus-001", goodConv(), 3)
	if err != nil {
		t.Fatal(err)
	}
	if r.Status != Ready || r.ContextVersion != 3 || r.SchemaVersion != "1" {
		t.Fatalf("got %+v", r)
	}
	if r.ResolvedContractID == nil || *r.ResolvedContractID != "ctr-001" {
		t.Fatalf("resolved = %v", r.ResolvedContractID)
	}
	if r.Blockers == nil || r.Errors == nil || len(r.Rules) != 5 {
		t.Fatalf("blockers/errors must be non-nil empty lists and 5 rules: %+v", r)
	}
}

func TestService_Validate_StaleBalance(t *testing.T) {
	f := goodFacts()
	f.Contracts = []ContractFact{contract("ctr-004", "DELINQUENT", 240*time.Hour)}
	r, err := newSvc(f, nil).Validate(context.Background(), "cus-004", goodConv(), 0)
	if err != nil {
		t.Fatal(err)
	}
	b := findBlocker(r, R2, "balance")
	if r.Status != NotReady || b == nil || b.Type != StaleData || b.Resolution != RefreshSystem {
		t.Fatalf("got status %s blocker %+v", r.Status, b)
	}
}

func TestService_Validate_Unsupported(t *testing.T) {
	f := goodFacts()
	f.JourneySupported = false
	r, err := newSvc(f, nil).Validate(context.Background(), "cus-005", goodConv(), 1)
	if err != nil {
		t.Fatal(err)
	}
	if r.Status != Unsupported || len(r.Blockers) != 0 || r.ContextVersion != 1 {
		t.Fatalf("got %+v", r)
	}
}

func TestService_Validate_NoActiveConditions_ReturnsError(t *testing.T) {
	f := goodFacts()
	f.HasActiveConditions = false
	f.ConditionsVersion = ""
	r, err := newSvc(f, nil).Validate(context.Background(), "cus-001", goodConv(), 0)
	if err != nil {
		t.Fatalf("a missing condition is a result, not an error: %v", err)
	}
	if r.Status != Error || len(r.Errors) != 1 || r.Errors[0].Code != ErrNoConditions {
		t.Fatalf("got %+v", r)
	}
}

func TestService_Validate_PropagatesRepositoryErrors(t *testing.T) {
	boom := errors.New("db down")
	if _, err := newSvc(Facts{}, boom).Validate(context.Background(), "cus-001", goodConv(), 0); !errors.Is(err, boom) {
		t.Fatalf("err = %v", err)
	}
	if _, err := newSvc(Facts{}, ErrCustomerNotFound).Validate(context.Background(), "cus-999", goodConv(), 0); !errors.Is(err, ErrCustomerNotFound) {
		t.Fatalf("err = %v", err)
	}
	c := goodConv()
	c.ContractID = "ctr-999"
	if _, err := newSvc(goodFacts(), nil).Validate(context.Background(), "cus-001", c, 0); !errors.Is(err, ErrContractNotOwned) {
		t.Fatalf("err = %v", err)
	}
}
