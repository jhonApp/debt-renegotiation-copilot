package readiness

import (
	"errors"
	"reflect"
	"testing"
	"time"
)

var (
	now    = time.Date(2026, 12, 7, 12, 0, 0, 0, time.UTC)
	maxAge = 24 * time.Hour
)

func ptr(v int64) *int64 { return &v }

func contract(id, status string, age time.Duration) ContractFact {
	return ContractFact{ContractID: id, Status: status, BalanceAsOf: now.Add(-age)}
}

// goodFacts: supported journey, one fresh active contract, conditions v1 in force.
func goodFacts() Facts {
	return Facts{
		JourneySupported:    true,
		Contracts:           []ContractFact{contract("ctr-001", "DELINQUENT", time.Hour)},
		HasActiveConditions: true,
		ConditionsVersion:   "v1",
	}
}

// goodConv: everything the conversation must provide.
func goodConv() Conversation {
	return Conversation{
		ConditionsVersion:    "v1",
		Objective:            "REDUCE_INSTALLMENT",
		ObjectiveConfirmed:   true,
		MonthlyCapacityCents: ptr(120000),
		CapacityConfirmed:    true,
	}
}

func eval(t *testing.T, f Facts, c Conversation) Result {
	t.Helper()
	r, err := Evaluate(f, c, now, maxAge)
	if err != nil {
		t.Fatalf("Evaluate: %v", err)
	}
	return r
}

func ruleResult(r Result, id string) RuleResult {
	for _, o := range r.Rules {
		if o.RuleID == id {
			return o.Result
		}
	}
	return ""
}

func findBlocker(r Result, rule, field string) *Blocker {
	for i := range r.Blockers {
		b := r.Blockers[i]
		if b.RuleID != nil && *b.RuleID == rule && b.Field == field {
			return &b
		}
	}
	return nil
}

func TestEvaluate_AllRulesPass_Ready(t *testing.T) {
	r := eval(t, goodFacts(), goodConv())
	if r.Status != Ready || len(r.Blockers) != 0 || len(r.Errors) != 0 {
		t.Fatalf("got %+v", r)
	}
	if r.ResolvedContractID == nil || *r.ResolvedContractID != "ctr-001" {
		t.Fatalf("resolved contract = %v", r.ResolvedContractID)
	}
	for _, id := range []string{R1, R2, R3, R4, R5} {
		if ruleResult(r, id) != Pass {
			t.Fatalf("%s = %s", id, ruleResult(r, id))
		}
	}
}

func TestR1_ContractResolution(t *testing.T) {
	two := goodFacts()
	two.Contracts = []ContractFact{contract("ctr-001", "DELINQUENT", time.Hour), contract("ctr-002", "ACTIVE", time.Hour)}
	settled := goodFacts()
	settled.Contracts = []ContractFact{contract("ctr-001", "SETTLED", time.Hour)}
	none := goodFacts()
	none.Contracts = nil

	tests := []struct {
		name       string
		facts      Facts
		contractID string
		wantErr    error
		wantBlock  *Blocker // nil: R1 passes
		wantRes    string   // resolved contract id, "" for nil
		wantR2     RuleResult
	}{
		{name: "single contract resolves automatically", facts: goodFacts(), wantRes: "ctr-001", wantR2: Pass},
		{name: "given contract passes", facts: two, contractID: "ctr-002", wantRes: "ctr-002", wantR2: Pass},
		{name: "two contracts without id", facts: two, wantR2: Skipped,
			wantBlock: &Blocker{Field: "contract_id", Type: MissingField, Resolution: AskCustomer, Detail: DetailMissing}},
		{name: "settled contract", facts: settled, wantR2: Skipped,
			wantBlock: &Blocker{Field: "contract_id", Type: Unknown, Resolution: HumanReview}},
		{name: "settled contract given explicitly", facts: settled, contractID: "ctr-001", wantR2: Skipped,
			wantBlock: &Blocker{Field: "contract_id", Type: Unknown, Resolution: HumanReview}},
		{name: "no contracts", facts: none, wantR2: Skipped,
			wantBlock: &Blocker{Field: "contract_id", Type: Unknown, Resolution: HumanReview}},
		{name: "contract of another customer", facts: goodFacts(), contractID: "ctr-999", wantErr: ErrContractNotOwned},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			c := goodConv()
			c.ContractID = tc.contractID
			r, err := Evaluate(tc.facts, c, now, maxAge)
			if !errors.Is(err, tc.wantErr) {
				t.Fatalf("err = %v, want %v", err, tc.wantErr)
			}
			if tc.wantErr != nil {
				return
			}
			got := ""
			if r.ResolvedContractID != nil {
				got = *r.ResolvedContractID
			}
			if got != tc.wantRes {
				t.Fatalf("resolved = %q, want %q", got, tc.wantRes)
			}
			if ruleResult(r, R2) != tc.wantR2 {
				t.Fatalf("R2 = %s, want %s", ruleResult(r, R2), tc.wantR2)
			}
			b := findBlocker(r, R1, "contract_id")
			if tc.wantBlock == nil {
				if b != nil || ruleResult(r, R1) != Pass {
					t.Fatalf("expected R1 to pass, got blocker %+v result %s", b, ruleResult(r, R1))
				}
				return
			}
			if b == nil || b.Type != tc.wantBlock.Type || b.Resolution != tc.wantBlock.Resolution || b.Detail != tc.wantBlock.Detail {
				t.Fatalf("blocker = %+v, want %+v", b, tc.wantBlock)
			}
			if ruleResult(r, R1) != Block {
				t.Fatalf("R1 = %s", ruleResult(r, R1))
			}
		})
	}
}

func TestR2_BalanceAgeBoundary(t *testing.T) {
	tests := []struct {
		name  string
		age   time.Duration
		stale bool
	}{
		{"fresh", time.Hour, false},
		{"one second under the limit", maxAge - time.Second, false},
		{"exactly at the limit", maxAge, false},
		{"sub-second over the limit counts as whole seconds", maxAge + 500*time.Millisecond, false},
		{"one second over the limit", maxAge + time.Second, true},
		{"ten days", 240 * time.Hour, true},
		{"future balance date counts as age zero", -time.Hour, false},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			f := goodFacts()
			f.Contracts = []ContractFact{contract("ctr-001", "DELINQUENT", tc.age)}
			r := eval(t, f, goodConv())
			b := findBlocker(r, R2, "balance")
			if tc.stale {
				if b == nil || b.Type != StaleData || b.Resolution != RefreshSystem || r.Status != NotReady {
					t.Fatalf("want stale blocker, got %+v status %s", b, r.Status)
				}
				if ruleResult(r, R2) != Block {
					t.Fatalf("R2 = %s", ruleResult(r, R2))
				}
				return
			}
			if b != nil || r.Status != Ready {
				t.Fatalf("want fresh, got %+v status %s", b, r.Status)
			}
		})
	}
}

func TestR3_ConditionsVersion(t *testing.T) {
	t.Run("matching version passes", func(t *testing.T) {
		if r := eval(t, goodFacts(), goodConv()); ruleResult(r, R3) != Pass {
			t.Fatalf("R3 = %s", ruleResult(r, R3))
		}
	})
	t.Run("absent version is missing, refresh the system", func(t *testing.T) {
		c := goodConv()
		c.ConditionsVersion = ""
		b := findBlocker(eval(t, goodFacts(), c), R3, "conditions_version")
		if b == nil || b.Type != MissingField || b.Resolution != RefreshSystem || b.Detail != DetailMissing {
			t.Fatalf("blocker = %+v", b)
		}
	})
	t.Run("different version is stale, refresh the system", func(t *testing.T) {
		c := goodConv()
		c.ConditionsVersion = "v0"
		r := eval(t, goodFacts(), c)
		b := findBlocker(r, R3, "conditions_version")
		if b == nil || b.Type != StaleData || b.Resolution != RefreshSystem || r.Status != NotReady {
			t.Fatalf("blocker = %+v status %s", b, r.Status)
		}
	})
	t.Run("no active condition is ERROR", func(t *testing.T) {
		f := goodFacts()
		f.HasActiveConditions = false
		f.ConditionsVersion = ""
		r := eval(t, f, goodConv())
		if r.Status != Error || len(r.Errors) != 1 || r.Errors[0].Code != ErrNoConditions || r.Errors[0].RuleID != R3 {
			t.Fatalf("got %+v", r)
		}
		if ruleResult(r, R3) != Block {
			t.Fatalf("R3 = %s", ruleResult(r, R3))
		}
	})
}

func TestR4_R5_ObjectiveAndCapacity(t *testing.T) {
	tests := []struct {
		name    string
		mutate  func(*Conversation)
		rule    string
		field   string
		detail  string
		blocked bool
	}{
		{"objective missing", func(c *Conversation) { c.Objective = "" }, R4, "renegotiation_objective", DetailMissing, true},
		{"objective unconfirmed", func(c *Conversation) { c.ObjectiveConfirmed = false }, R4, "renegotiation_objective", DetailUnconfirmed, true},
		{"capacity missing", func(c *Conversation) { c.MonthlyCapacityCents = nil }, R5, "monthly_payment_capacity", DetailMissing, true},
		{"capacity unconfirmed", func(c *Conversation) { c.CapacityConfirmed = false }, R5, "monthly_payment_capacity", DetailUnconfirmed, true},
		{"pay off faster is accepted", func(c *Conversation) { c.Objective = "PAY_OFF_FASTER" }, R4, "renegotiation_objective", "", false},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			c := goodConv()
			tc.mutate(&c)
			r := eval(t, goodFacts(), c)
			b := findBlocker(r, tc.rule, tc.field)
			if !tc.blocked {
				if b != nil || r.Status != Ready {
					t.Fatalf("want ready, got %+v status %s", b, r.Status)
				}
				return
			}
			if b == nil || b.Type != MissingField || b.Resolution != AskCustomer || b.Detail != tc.detail {
				t.Fatalf("blocker = %+v, want detail %s", b, tc.detail)
			}
			if r.Status != NotReady || ruleResult(r, tc.rule) != Block {
				t.Fatalf("status %s, %s = %s", r.Status, tc.rule, ruleResult(r, tc.rule))
			}
		})
	}
}

func TestConflicts_BlockingBecomesContradiction(t *testing.T) {
	t.Run("blocking income conflict maps to R5", func(t *testing.T) {
		c := goodConv()
		c.Conflicts = []Conflict{{Field: "declared_monthly_income", Blocking: true}}
		r := eval(t, goodFacts(), c)
		b := findBlocker(r, R5, "declared_monthly_income")
		if b == nil || b.Type != Contradiction || b.Resolution != AskCustomer || r.Status != NotReady {
			t.Fatalf("blocker = %+v status %s", b, r.Status)
		}
		if ruleResult(r, R5) != Block {
			t.Fatalf("R5 = %s", ruleResult(r, R5))
		}
	})
	t.Run("non blocking conflict is ignored", func(t *testing.T) {
		c := goodConv()
		c.Conflicts = []Conflict{{Field: "declared_monthly_income", Blocking: false}}
		if r := eval(t, goodFacts(), c); r.Status != Ready || len(r.Blockers) != 0 {
			t.Fatalf("got %+v", r)
		}
	})
	t.Run("unknown field needs human review with null rule id", func(t *testing.T) {
		c := goodConv()
		c.Conflicts = []Conflict{{Field: "favorite_color", Blocking: true}}
		r := eval(t, goodFacts(), c)
		if len(r.Blockers) != 1 || r.Blockers[0].RuleID != nil || r.Blockers[0].Type != Unknown || r.Blockers[0].Resolution != HumanReview {
			t.Fatalf("blockers = %+v", r.Blockers)
		}
		if r.Status != NotReady {
			t.Fatalf("status = %s", r.Status)
		}
	})
	t.Run("duplicate fields yield one blocker", func(t *testing.T) {
		c := goodConv()
		c.Conflicts = []Conflict{{Field: "renegotiation_objective", Blocking: true}, {Field: "renegotiation_objective", Blocking: true}}
		if r := eval(t, goodFacts(), c); len(r.Blockers) != 1 {
			t.Fatalf("blockers = %+v", r.Blockers)
		}
	})
}

func TestEvaluate_AggregatesAllBlockers(t *testing.T) {
	f := goodFacts()
	f.Contracts = []ContractFact{contract("ctr-001", "DELINQUENT", 240*time.Hour)}
	c := Conversation{Conflicts: []Conflict{{Field: "declared_monthly_income", Blocking: true}, {Field: "zzz", Blocking: true}}}
	r := eval(t, f, c)

	var got []string
	for _, b := range r.Blockers {
		rule := "null"
		if b.RuleID != nil {
			rule = *b.RuleID
		}
		got = append(got, rule+":"+b.Field)
	}
	want := []string{
		"R2:balance",
		"R3:conditions_version",
		"R4:renegotiation_objective",
		"R5:declared_monthly_income",
		"R5:monthly_payment_capacity",
		"null:zzz",
	}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("blockers = %v\nwant       %v", got, want)
	}
	if r.Status != NotReady {
		t.Fatalf("status = %s", r.Status)
	}
}

func TestEvaluate_StatusPrecedence(t *testing.T) {
	// UNSUPPORTED wins over everything, with no blockers and every rule skipped.
	t.Run("unsupported beats error and blockers", func(t *testing.T) {
		f := goodFacts()
		f.JourneySupported = false
		f.HasActiveConditions = false
		r := eval(t, f, Conversation{})
		if r.Status != Unsupported || len(r.Blockers) != 0 || len(r.Errors) != 0 || r.ResolvedContractID != nil {
			t.Fatalf("got %+v", r)
		}
		for _, id := range []string{R1, R2, R3, R4, R5} {
			if ruleResult(r, id) != Skipped {
				t.Fatalf("%s = %s", id, ruleResult(r, id))
			}
		}
	})
	// ERROR wins over NOT_READY, and the blockers found are still reported.
	t.Run("error beats not ready", func(t *testing.T) {
		f := goodFacts()
		f.HasActiveConditions = false
		c := goodConv()
		c.MonthlyCapacityCents = nil
		r := eval(t, f, c)
		if r.Status != Error || len(r.Blockers) != 1 {
			t.Fatalf("got status %s blockers %+v", r.Status, r.Blockers)
		}
	})
	t.Run("not ready beats ready", func(t *testing.T) {
		c := goodConv()
		c.CapacityConfirmed = false
		if r := eval(t, goodFacts(), c); r.Status != NotReady {
			t.Fatalf("status = %s", r.Status)
		}
	})
	t.Run("unsupported is reported even with an unowned contract unchecked order", func(t *testing.T) {
		f := goodFacts()
		f.JourneySupported = false
		c := goodConv()
		c.ContractID = "ctr-999"
		if _, err := Evaluate(f, c, now, maxAge); !errors.Is(err, ErrContractNotOwned) {
			t.Fatalf("err = %v", err)
		}
	})
}

func TestEvaluate_Deterministic(t *testing.T) {
	f := goodFacts()
	f.Contracts = []ContractFact{contract("ctr-001", "DELINQUENT", 240*time.Hour)}
	c := Conversation{Conflicts: []Conflict{{Field: "zzz", Blocking: true}, {Field: "declared_monthly_income", Blocking: true}}}
	first := eval(t, f, c)
	for i := 0; i < 20; i++ {
		if got := eval(t, f, c); !reflect.DeepEqual(got, first) {
			t.Fatalf("run %d differs:\n%+v\n%+v", i, got, first)
		}
	}
}
