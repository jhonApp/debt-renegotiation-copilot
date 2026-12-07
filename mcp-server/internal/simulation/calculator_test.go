package simulation

import (
	"errors"
	"math"
	"testing"
)

func TestCalculate_ReferenceCaseAandB(t *testing.T) {
	const balance, capacity = 1800000, 120000 // R$ 18.000,00 and R$ 1.200,00 (ADR-007)
	a, err := Calculate(balance, Condition{ConditionID: "cond-A", Label: "Cenario A - 12 meses", TermMonths: 12, ChargesCents: 180000}, capacity)
	if err != nil {
		t.Fatal(err)
	}
	wantA := Scenario{ConditionID: "cond-A", Label: "Cenario A - 12 meses", TermMonths: 12, ChargesCents: 180000,
		TotalCents: 1980000, InstallmentCents: 165000, FitsCapacity: false}
	if a != wantA {
		t.Fatalf("A = %+v, want %+v", a, wantA)
	}
	b, err := Calculate(balance, Condition{ConditionID: "cond-B", Label: "Cenario B - 24 meses", TermMonths: 24, ChargesCents: 540000}, capacity)
	if err != nil {
		t.Fatal(err)
	}
	wantB := Scenario{ConditionID: "cond-B", Label: "Cenario B - 24 meses", TermMonths: 24, ChargesCents: 540000,
		TotalCents: 2340000, InstallmentCents: 97500, FitsCapacity: true}
	if b != wantB {
		t.Fatalf("B = %+v, want %+v", b, wantB)
	}
}

func TestCalculate_InstallmentRoundsUp(t *testing.T) {
	tests := []struct {
		name           string
		balance, extra int64
		term           int
		capacity       int64
		wantTotal      int64
		wantInstall    int64
		wantFits       bool
	}{
		{"exact division stays exact", 1000, 200, 12, 100, 1200, 100, true},
		{"remainder of 1 rounds up", 1000, 201, 12, 100, 1201, 101, false},
		{"remainder of term-1 rounds up", 1000, 199, 12, 100, 1199, 100, true}, // 1199/12 = 99.9 -> 100
		{"one cent total, long term", 1, 0, 24, 1, 1, 1, true},
		{"zero charges", 1800000, 0, 12, 150000, 1800000, 150000, true},
		{"term of one month pays everything", 5000, 100, 1, 5100, 5100, 5100, true},
		{"installment equals capacity fits", 1200, 0, 12, 100, 1200, 100, true},
		{"installment one cent above capacity does not fit", 1201, 0, 12, 100, 1201, 101, false},
		{"zero balance with charges", 0, 120, 12, 10, 120, 10, true},
		{"large values stay exact", 9_000_000_000_000_000, 7, 24, math.MaxInt64, 9_000_000_000_000_007, 375_000_000_000_001, true},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			s, err := Calculate(tc.balance, Condition{TermMonths: tc.term, ChargesCents: tc.extra}, tc.capacity)
			if err != nil {
				t.Fatal(err)
			}
			if s.TotalCents != tc.wantTotal || s.InstallmentCents != tc.wantInstall || s.FitsCapacity != tc.wantFits {
				t.Fatalf("got total=%d installment=%d fits=%v, want %d %d %v",
					s.TotalCents, s.InstallmentCents, s.FitsCapacity, tc.wantTotal, tc.wantInstall, tc.wantFits)
			}
			// The installments must cover the total and exceed it by less than one cent per month.
			paid := s.InstallmentCents * int64(tc.term)
			if paid < s.TotalCents || paid-s.TotalCents >= int64(tc.term) {
				t.Fatalf("installments %d vs total %d break the remainder rule", paid, s.TotalCents)
			}
		})
	}
}

func TestCalculate_OverflowIsError(t *testing.T) {
	tests := []struct {
		name    string
		balance int64
		charges int64
		term    int
		err     error
	}{
		{"sum overflows by one", math.MaxInt64, 1, 12, ErrOverflow},
		{"both large", math.MaxInt64/2 + 1, math.MaxInt64/2 + 1, 24, ErrOverflow},
		{"sum exactly at the limit is fine", math.MaxInt64 - 5, 5, 1, nil},
		{"negative balance", -1, 0, 12, ErrInvalidCondition},
		{"negative charges", 100, -1, 12, ErrInvalidCondition},
		{"zero term", 100, 0, 0, ErrInvalidCondition},
		{"negative term", 100, 0, -3, ErrInvalidCondition},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			_, err := Calculate(tc.balance, Condition{TermMonths: tc.term, ChargesCents: tc.charges}, 1)
			if !errors.Is(err, tc.err) {
				t.Fatalf("err = %v, want %v", err, tc.err)
			}
		})
	}
}
