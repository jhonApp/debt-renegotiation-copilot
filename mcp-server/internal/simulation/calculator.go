package simulation

import (
	"errors"
	"math"
)

var (
	// ErrOverflow means balance + charges does not fit in an int64.
	ErrOverflow = errors.New("calculation overflow")
	// ErrInvalidCondition means a negative amount or a non-positive term reached the calculator.
	ErrInvalidCondition = errors.New("invalid balance or condition")
)

// Calculate applies ADR-007 to one condition:
//
//	total       = balance + charges
//	installment = ceil(total / term)
//	fits        = installment <= capacity
//
// The installment rounds up on any remainder, so it never understates the payment; the
// installments may add up to at most term-1 cents more than total. The function is pure.
func Calculate(balanceCents int64, c Condition, capacityCents int64) (Scenario, error) {
	if balanceCents < 0 || c.ChargesCents < 0 || c.TermMonths <= 0 {
		return Scenario{}, ErrInvalidCondition
	}
	if balanceCents > math.MaxInt64-c.ChargesCents {
		return Scenario{}, ErrOverflow
	}
	total := balanceCents + c.ChargesCents
	term := int64(c.TermMonths)
	installment := total / term
	if total%term != 0 {
		installment++ // cannot overflow: a remainder needs term >= 2, so installment <= MaxInt64/2
	}
	return Scenario{
		ConditionID:      c.ConditionID,
		Label:            c.Label,
		TermMonths:       c.TermMonths,
		ChargesCents:     c.ChargesCents,
		TotalCents:       total,
		InstallmentCents: installment,
		FitsCapacity:     installment <= capacityCents,
	}, nil
}
