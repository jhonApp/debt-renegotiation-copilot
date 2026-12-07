package customer

import (
	"context"
	"errors"
	"time"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/apperror"
)

// ErrNotFound is returned by a Repository when the customer does not exist.
var ErrNotFound = errors.New("customer not found")

// Repository is defined here, next to its consumer (ADR-009).
type Repository interface {
	LoadContext(ctx context.Context, customerID string) (Snapshot, error)
}

type Clock interface{ Now() time.Time }

type SystemClock struct{}

func (SystemClock) Now() time.Time { return time.Now() }

const SchemaVersion = "1"

type Service struct {
	repo  Repository
	clock Clock
}

func NewService(repo Repository, clock Clock) *Service { return &Service{repo: repo, clock: clock} }

// GetContext assembles the response with ages. It never judges whether data is stale (RF-03 owns R2).
func (s *Service) GetContext(ctx context.Context, customerID string) (*Response, error) {
	snap, err := s.repo.LoadContext(ctx, customerID)
	if err != nil {
		if errors.Is(err, ErrNotFound) {
			return nil, apperror.New(apperror.NotFound, "customer not found")
		}
		return nil, apperror.Wrap(apperror.Internal, "internal error", err)
	}
	now := s.clock.Now().UTC()
	p := snap.Profile
	resp := &Response{
		SchemaVersion: SchemaVersion,
		RetrievedAt:   now,
		Customer: CustomerBlock{
			CustomerID: p.CustomerID, Name: p.Name, Segment: p.Segment,
			DeclaredMonthlyIncomeCents: p.DeclaredMonthlyIncomeCents,
			IncomeAsOf:                 p.IncomeAsOf.UTC(), IncomeAgeSeconds: ageSeconds(now, p.IncomeAsOf),
			JourneySupported: p.JourneySupported, Source: p.Source,
		},
		Contracts:  make([]ContractBlock, 0, len(snap.Contracts)),
		Conditions: ConditionsBlock{Items: make([]ConditionBlock, 0, len(snap.Conditions))},
	}
	for _, c := range snap.Contracts {
		cb := ContractBlock{
			ContractID: c.ContractID, Product: c.Product, Status: c.Status,
			BalanceCents: c.BalanceCents, BalanceAsOf: c.BalanceAsOf.UTC(),
			BalanceAgeSeconds: ageSeconds(now, c.BalanceAsOf), Source: c.Source,
			Debts: make([]DebtBlock, 0, len(c.Debts)),
		}
		for _, d := range c.Debts {
			cb.Debts = append(cb.Debts, DebtBlock{
				DebtID: d.DebtID, AmountCents: d.AmountCents, DaysOverdue: d.DaysOverdue,
				AsOf: d.AsOf.UTC(), AgeSeconds: ageSeconds(now, d.AsOf),
			})
		}
		resp.Contracts = append(resp.Contracts, cb)
	}
	var newest time.Time
	for _, c := range snap.Conditions {
		resp.Conditions.Items = append(resp.Conditions.Items, ConditionBlock{
			ConditionID: c.ConditionID, Label: c.Label, TermMonths: c.TermMonths,
			ChargesCents: c.ChargesCents, ValidFrom: c.ValidFrom.UTC(), Source: c.Source,
		})
		if c.ValidFrom.After(newest) {
			newest = c.ValidFrom
			resp.Conditions.ConditionsVersion = c.ConditionsVersion
		}
	}
	return resp, nil
}

// ageSeconds is now - asOf in whole seconds, never negative.
func ageSeconds(now, asOf time.Time) int64 {
	if d := now.Sub(asOf); d > 0 {
		return int64(d / time.Second)
	}
	return 0
}
