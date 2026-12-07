// Package customer holds the domain types and the use case behind get_customer_context.
// Money is int64 cents (ADR-007); ages are integer seconds; no floats.
package customer

import "time"

// ---- Snapshot: what the repository returns (no ages) ----

type Profile struct {
	CustomerID                 string
	Name                       string
	Segment                    string
	DeclaredMonthlyIncomeCents int64
	IncomeAsOf                 time.Time
	JourneySupported           bool
	Source                     string
}

type Debt struct {
	DebtID      string
	AmountCents int64
	DaysOverdue int
	AsOf        time.Time
}

type Contract struct {
	ContractID   string
	Product      string
	Status       string
	BalanceCents int64
	BalanceAsOf  time.Time
	Source       string
	Debts        []Debt
}

type Condition struct {
	ConditionID       string
	ConditionsVersion string
	Label             string
	TermMonths        int
	ChargesCents      int64
	ValidFrom         time.Time
	Source            string
}

type Snapshot struct {
	Profile    Profile
	Contracts  []Contract
	Conditions []Condition
}

// ---- Response: the JSON contract of the tool (spec section 5) ----

type Response struct {
	SchemaVersion string          `json:"schema_version"`
	RetrievedAt   time.Time       `json:"retrieved_at"`
	Customer      CustomerBlock   `json:"customer"`
	Contracts     []ContractBlock `json:"contracts"`
	Conditions    ConditionsBlock `json:"conditions"`
}

type CustomerBlock struct {
	CustomerID                 string    `json:"customer_id"`
	Name                       string    `json:"name"`
	Segment                    string    `json:"segment"`
	DeclaredMonthlyIncomeCents int64     `json:"declared_monthly_income_cents"`
	IncomeAsOf                 time.Time `json:"income_as_of"`
	IncomeAgeSeconds           int64     `json:"income_age_seconds"`
	JourneySupported           bool      `json:"journey_supported"`
	Source                     string    `json:"source"`
}

type ContractBlock struct {
	ContractID        string      `json:"contract_id"`
	Product           string      `json:"product"`
	Status            string      `json:"status"`
	BalanceCents      int64       `json:"balance_cents"`
	BalanceAsOf       time.Time   `json:"balance_as_of"`
	BalanceAgeSeconds int64       `json:"balance_age_seconds"`
	Source            string      `json:"source"`
	Debts             []DebtBlock `json:"debts"`
}

type DebtBlock struct {
	DebtID      string    `json:"debt_id"`
	AmountCents int64     `json:"amount_cents"`
	DaysOverdue int       `json:"days_overdue"`
	AsOf        time.Time `json:"as_of"`
	AgeSeconds  int64     `json:"age_seconds"`
}

type ConditionsBlock struct {
	ConditionsVersion string           `json:"conditions_version"`
	Items             []ConditionBlock `json:"items"`
}

type ConditionBlock struct {
	ConditionID  string    `json:"condition_id"`
	Label        string    `json:"label"`
	TermMonths   int       `json:"term_months"`
	ChargesCents int64     `json:"charges_cents"`
	ValidFrom    time.Time `json:"valid_from"`
	Source       string    `json:"source"`
}
