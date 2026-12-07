// Package simulation computes renegotiation scenarios from official data (ADR-007).
// Money is int64 cents; there is no floating point anywhere. It is pure domain code:
// no SDK, no database, and no dependency on the readiness package.
package simulation

import (
	"errors"
	"time"
)

type Status string

const (
	Success      Status = "SUCCESS"
	NoScenarios  Status = "NO_SCENARIOS"
	StaleContext Status = "STALE_CONTEXT"
	Error        Status = "ERROR"
)

// Error codes carried in Result.Errors when the status is ERROR.
const (
	ErrContractSettled     = "CONTRACT_SETTLED"
	ErrJourneyUnsupported  = "JOURNEY_UNSUPPORTED"
	ErrBalanceStale        = "BALANCE_STALE"
	ErrCalculationOverflow = "CALCULATION_OVERFLOW"
)

var (
	// ErrContractNotOwned means the contract_id is not one of the customer's contracts.
	// Callers map it to NOT_AUTHORIZED so that contract existence is not leaked.
	ErrContractNotOwned = errors.New("contract does not belong to the customer")
	// ErrCustomerNotFound is returned by a FactsRepository when the customer does not exist.
	ErrCustomerNotFound = errors.New("customer not found")
)

// Contract is the official data of the contract being simulated.
type Contract struct {
	ContractID   string
	Status       string
	BalanceCents int64
	BalanceAsOf  time.Time
}

// Condition is one renegotiation condition valid now.
type Condition struct {
	ConditionID  string
	Label        string
	TermMonths   int
	ChargesCents int64
}

// Facts is the official data. It never comes from the caller.
type Facts struct {
	JourneySupported bool
	Contract         Contract
	// ConditionsVersion is the current version; Conditions holds its rows valid now,
	// ordered by term. Both are empty when no condition is valid.
	ConditionsVersion string
	Conditions        []Condition
}

// Request is what only the caller knows.
type Request struct {
	ContractID           string
	ConditionsVersion    string
	Objective            string
	MonthlyCapacityCents int64
}

type Scenario struct {
	ConditionID      string `json:"condition_id"`
	Label            string `json:"label"`
	TermMonths       int    `json:"term_months"`
	ChargesCents     int64  `json:"charges_cents"`
	TotalCents       int64  `json:"total_cents"`
	InstallmentCents int64  `json:"installment_cents"`
	FitsCapacity     bool   `json:"fits_capacity"`
}

type ErrorEntry struct {
	Code    string `json:"code"`
	Message string `json:"message"`
}

// Result is the tool output (spec Section 5).
type Result struct {
	SchemaVersion            string       `json:"schema_version"`
	Status                   Status       `json:"status"`
	ContextVersion           int          `json:"context_version"`
	ContractID               string       `json:"contract_id"`
	Objective                string       `json:"objective"`
	ConditionsVersion        string       `json:"conditions_version"`
	CurrentConditionsVersion *string      `json:"current_conditions_version"`
	BalanceCents             int64        `json:"balance_cents"`
	MonthlyCapacityCents     int64        `json:"monthly_capacity_cents"`
	Scenarios                []Scenario   `json:"scenarios"`
	Errors                   []ErrorEntry `json:"errors"`
}
