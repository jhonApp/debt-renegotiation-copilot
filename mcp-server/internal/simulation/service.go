package simulation

import (
	"context"
	"errors"
	"time"
)

const schemaVersion = "1"

// FactsRepository is defined here, next to its consumer (ADR-009).
type FactsRepository interface {
	SimulationFacts(ctx context.Context, customerID, contractID string) (Facts, error)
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

// Simulate loads the official facts, revalidates what the calculation needs and builds one
// scenario per current condition. Precedence: ERROR > STALE_CONTEXT > NO_SCENARIOS > SUCCESS.
// It returns ErrContractNotOwned or ErrCustomerNotFound (mapped to NOT_AUTHORIZED by the handler);
// any other error is an infrastructure failure.
func (s *Service) Simulate(ctx context.Context, customerID string, req Request, contextVersion int) (Result, error) {
	facts, err := s.repo.SimulationFacts(ctx, customerID, req.ContractID)
	if err != nil {
		return Result{}, err
	}

	res := Result{
		SchemaVersion:        schemaVersion,
		ContextVersion:       contextVersion,
		ContractID:           req.ContractID,
		Objective:            req.Objective,
		ConditionsVersion:    req.ConditionsVersion,
		BalanceCents:         facts.Contract.BalanceCents,
		MonthlyCapacityCents: req.MonthlyCapacityCents,
		Scenarios:            []Scenario{},
		Errors:               []ErrorEntry{},
	}
	if len(facts.Conditions) > 0 {
		current := facts.ConditionsVersion
		res.CurrentConditionsVersion = &current
	}

	// Revalidation: any failure makes the simulation impossible.
	if !facts.JourneySupported {
		res.Errors = append(res.Errors, ErrorEntry{Code: ErrJourneyUnsupported, Message: "the customer journey is not supported"})
	}
	if facts.Contract.Status == "SETTLED" {
		res.Errors = append(res.Errors, ErrorEntry{Code: ErrContractSettled, Message: "the contract is already settled"})
	}
	if s.balanceIsStale(facts.Contract.BalanceAsOf) {
		res.Errors = append(res.Errors, ErrorEntry{Code: ErrBalanceStale, Message: "the balance is older than the allowed limit"})
	}
	if len(res.Errors) > 0 {
		res.Status = Error
		return res, nil
	}

	if len(facts.Conditions) > 0 && req.ConditionsVersion != facts.ConditionsVersion {
		res.Status = StaleContext
		return res, nil
	}
	if len(facts.Conditions) == 0 || facts.Contract.BalanceCents == 0 {
		res.Status = NoScenarios
		return res, nil
	}

	for _, c := range facts.Conditions {
		sc, err := Calculate(facts.Contract.BalanceCents, c, req.MonthlyCapacityCents)
		if errors.Is(err, ErrOverflow) {
			res.Scenarios = []Scenario{}
			res.Errors = append(res.Errors, ErrorEntry{Code: ErrCalculationOverflow, Message: "the amounts are too large to calculate"})
			res.Status = Error
			return res, nil
		}
		if err != nil {
			return Result{}, err // invalid data from the database: an infrastructure failure
		}
		res.Scenarios = append(res.Scenarios, sc)
	}
	res.Status = Success
	return res, nil
}

// balanceIsStale compares whole seconds; a future date counts as age 0.
func (s *Service) balanceIsStale(asOf time.Time) bool {
	age := s.clock.Now().Sub(asOf)
	if age < 0 {
		age = 0
	}
	return int64(age/time.Second) > int64(s.maxAge/time.Second)
}
