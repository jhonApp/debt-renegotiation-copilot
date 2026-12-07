package readiness

import (
	"context"
	"errors"
	"time"
)

// ErrCustomerNotFound is returned by a FactsRepository when the customer does not exist.
// Callers treat it like an unauthorized request, so customer existence is not leaked.
var ErrCustomerNotFound = errors.New("customer not found")

// FactsRepository is defined here, next to its consumer (ADR-009).
type FactsRepository interface {
	ReadinessFacts(ctx context.Context, customerID string) (Facts, error)
}

// Clock is satisfied by customer.SystemClock and by fixed clocks in tests.
type Clock interface{ Now() time.Time }

type Service struct {
	repo   FactsRepository
	clock  Clock
	maxAge time.Duration
}

func NewService(repo FactsRepository, clock Clock, maxAge time.Duration) *Service {
	return &Service{repo: repo, clock: clock, maxAge: maxAge}
}

// Validate loads the official facts and applies the rules to them and to the conversation facts.
// It returns ErrContractNotOwned or ErrCustomerNotFound (to be mapped to NOT_AUTHORIZED); any
// other error is an infrastructure failure.
func (s *Service) Validate(ctx context.Context, customerID string, conv Conversation, contextVersion int) (Result, error) {
	facts, err := s.repo.ReadinessFacts(ctx, customerID)
	if err != nil {
		return Result{}, err
	}
	res, err := Evaluate(facts, conv, s.clock.Now(), s.maxAge)
	if err != nil {
		return Result{}, err
	}
	res.ContextVersion = contextVersion
	return res, nil
}
