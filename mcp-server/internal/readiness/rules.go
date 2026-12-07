package readiness

import (
	"sort"
	"time"
)

const schemaVersion = "1"

// conflictRule maps a conflicting field to the rule it belongs to.
var conflictRule = map[string]string{
	"declared_monthly_income":  R5,
	"monthly_payment_capacity": R5,
	"renegotiation_objective":  R4,
	"contract_id":              R1,
}

func ruleID(id string) *string { return &id }

// Evaluate applies R1..R5 to the official facts and the conversation facts. It is deterministic:
// the same input always gives the same output. It returns ErrContractNotOwned when the caller's
// contract_id is not one of the customer's contracts (checked before anything else).
func Evaluate(f Facts, c Conversation, now time.Time, maxAge time.Duration) (Result, error) {
	res := Result{SchemaVersion: schemaVersion, Blockers: []Blocker{}, Errors: []ErrorEntry{}}

	var chosen *ContractFact
	if c.ContractID != "" {
		for i := range f.Contracts {
			if f.Contracts[i].ContractID == c.ContractID {
				chosen = &f.Contracts[i]
			}
		}
		if chosen == nil {
			return Result{}, ErrContractNotOwned
		}
	}

	if !f.JourneySupported {
		res.Status = Unsupported
		for _, id := range ruleOrder {
			res.Rules = append(res.Rules, RuleOutcome{RuleID: id, Result: Skipped})
		}
		return res, nil
	}

	outcome := map[string]RuleResult{R1: Pass, R2: Pass, R3: Pass, R4: Pass, R5: Pass}
	block := func(rule string, b Blocker) {
		outcome[rule] = Block
		b.RuleID = ruleID(rule)
		res.Blockers = append(res.Blockers, b)
	}

	// R1: contract identified.
	switch {
	case chosen != nil:
	case len(f.Contracts) == 1:
		chosen = &f.Contracts[0]
	case len(f.Contracts) == 0:
		block(R1, Blocker{Field: "contract_id", Type: Unknown, Resolution: HumanReview})
	default:
		block(R1, Blocker{Field: "contract_id", Type: MissingField, Resolution: AskCustomer, Detail: DetailMissing})
	}
	if chosen != nil && chosen.Status == "SETTLED" {
		block(R1, Blocker{Field: "contract_id", Type: Unknown, Resolution: HumanReview})
		chosen = nil
	}
	if chosen != nil {
		id := chosen.ContractID
		res.ResolvedContractID = &id
	}

	// R2: balance age, in whole seconds, only when a contract is resolved.
	if chosen == nil {
		outcome[R2] = Skipped
	} else {
		age := now.Sub(chosen.BalanceAsOf)
		if age < 0 {
			age = 0
		}
		if int64(age/time.Second) > int64(maxAge/time.Second) {
			block(R2, Blocker{Field: "balance", Type: StaleData, Resolution: RefreshSystem})
		}
	}

	// R3: the caller saw the current conditions version.
	switch {
	case !f.HasActiveConditions:
		outcome[R3] = Block
		res.Errors = append(res.Errors, ErrorEntry{RuleID: R3, Code: ErrNoConditions, Message: "no renegotiation condition is valid now"})
	case c.ConditionsVersion == "":
		block(R3, Blocker{Field: "conditions_version", Type: MissingField, Resolution: RefreshSystem, Detail: DetailMissing})
	case c.ConditionsVersion != f.ConditionsVersion:
		block(R3, Blocker{Field: "conditions_version", Type: StaleData, Resolution: RefreshSystem})
	}

	// R4 and R5: facts that only the conversation knows.
	switch {
	case c.Objective == "":
		block(R4, Blocker{Field: "renegotiation_objective", Type: MissingField, Resolution: AskCustomer, Detail: DetailMissing})
	case !c.ObjectiveConfirmed:
		block(R4, Blocker{Field: "renegotiation_objective", Type: MissingField, Resolution: AskCustomer, Detail: DetailUnconfirmed})
	}
	switch {
	case c.MonthlyCapacityCents == nil:
		block(R5, Blocker{Field: "monthly_payment_capacity", Type: MissingField, Resolution: AskCustomer, Detail: DetailMissing})
	case !c.CapacityConfirmed:
		block(R5, Blocker{Field: "monthly_payment_capacity", Type: MissingField, Resolution: AskCustomer, Detail: DetailUnconfirmed})
	}

	// Blocking conflicts reported by the caller (one blocker per field).
	seen := map[string]bool{}
	for _, cf := range c.Conflicts {
		if !cf.Blocking || seen[cf.Field] {
			continue
		}
		seen[cf.Field] = true
		rule, known := conflictRule[cf.Field]
		if !known {
			res.Blockers = append(res.Blockers, Blocker{Field: cf.Field, Type: Unknown, Resolution: HumanReview})
			continue
		}
		block(rule, Blocker{Field: cf.Field, Type: Contradiction, Resolution: AskCustomer})
	}

	for _, id := range ruleOrder {
		res.Rules = append(res.Rules, RuleOutcome{RuleID: id, Result: outcome[id]})
	}
	sortBlockers(res.Blockers)

	switch {
	case len(res.Errors) > 0:
		res.Status = Error
	case len(res.Blockers) > 0:
		res.Status = NotReady
	default:
		res.Status = Ready
	}
	return res, nil
}

// sortBlockers orders by rule id (nil last), then field, then type.
func sortBlockers(bs []Blocker) {
	rank := func(b Blocker) string {
		if b.RuleID == nil {
			return "~"
		}
		return *b.RuleID
	}
	sort.SliceStable(bs, func(i, j int) bool {
		if ri, rj := rank(bs[i]), rank(bs[j]); ri != rj {
			return ri < rj
		}
		if bs[i].Field != bs[j].Field {
			return bs[i].Field < bs[j].Field
		}
		return bs[i].Type < bs[j].Type
	})
}
