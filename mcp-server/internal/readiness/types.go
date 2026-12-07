// Package readiness decides whether there is enough reliable information to start a
// renegotiation simulation (rules R1..R5). It is pure domain code: no SDK, no database.
package readiness

import (
	"errors"
	"time"
)

type Status string

const (
	Ready       Status = "READY"
	NotReady    Status = "NOT_READY"
	Error       Status = "ERROR"
	Unsupported Status = "UNSUPPORTED"
)

type BlockerType string

const (
	MissingField  BlockerType = "MISSING_FIELD"
	StaleData     BlockerType = "STALE_DATA"
	Contradiction BlockerType = "CONTRADICTION"
	Unknown       BlockerType = "UNKNOWN"
)

type Resolution string

const (
	AskCustomer   Resolution = "ASK_CUSTOMER"
	RefreshSystem Resolution = "REFRESH_SYSTEM"
	HumanReview   Resolution = "HUMAN_REVIEW"
)

type RuleResult string

const (
	Pass    RuleResult = "PASS"
	Block   RuleResult = "BLOCK"
	Skipped RuleResult = "SKIPPED"
)

// Stable rule ids (never reused).
const (
	R1 = "R1" // contract identified
	R2 = "R2" // balance fresh
	R3 = "R3" // renegotiation conditions consulted
	R4 = "R4" // objective confirmed
	R5 = "R5" // monthly capacity declared and confirmed
)

var ruleOrder = []string{R1, R2, R3, R4, R5}

const (
	DetailMissing     = "MISSING"
	DetailUnconfirmed = "UNCONFIRMED"
	ErrNoConditions   = "NO_ACTIVE_CONDITIONS"
)

// ErrContractNotOwned means the caller sent a contract_id that is not one of the customer's contracts.
// Callers map it to NOT_AUTHORIZED so that contract existence is not leaked.
var ErrContractNotOwned = errors.New("contract does not belong to the customer")

// ContractFact is the official data of one contract, read from the database.
type ContractFact struct {
	ContractID  string
	Status      string
	BalanceAsOf time.Time
}

// Facts is the official data. It never comes from the caller.
type Facts struct {
	JourneySupported    bool
	Contracts           []ContractFact
	HasActiveConditions bool
	ConditionsVersion   string // current version; empty when there is no active condition
}

// Conflict is a divergence between sources reported by the Context Validator.
type Conflict struct {
	Field    string `json:"field"`
	Blocking bool   `json:"blocking"`
}

// Conversation is what only the conversation knows, sent by the caller.
type Conversation struct {
	ContractID           string
	ConditionsVersion    string
	Objective            string
	ObjectiveConfirmed   bool
	MonthlyCapacityCents *int64
	CapacityConfirmed    bool
	Conflicts            []Conflict
}

type Blocker struct {
	RuleID     *string     `json:"rule_id"`
	Field      string      `json:"field"`
	Type       BlockerType `json:"type"`
	Resolution Resolution  `json:"resolution"`
	Detail     string      `json:"detail,omitempty"`
}

type RuleOutcome struct {
	RuleID string     `json:"rule_id"`
	Result RuleResult `json:"result"`
}

type ErrorEntry struct {
	RuleID  string `json:"rule_id"`
	Code    string `json:"code"`
	Message string `json:"message"`
}

// Result is the tool output (spec Section 5).
type Result struct {
	SchemaVersion      string        `json:"schema_version"`
	Status             Status        `json:"status"`
	ContextVersion     int           `json:"context_version"`
	ResolvedContractID *string       `json:"resolved_contract_id"`
	Rules              []RuleOutcome `json:"rules"`
	Blockers           []Blocker     `json:"blockers"`
	Errors             []ErrorEntry  `json:"errors"`
}
