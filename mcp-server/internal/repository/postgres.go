// Package repository reads the domain tables with the read-only role (SELECT only).
package repository

import (
	"context"
	"errors"
	"fmt"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/customer"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/readiness"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/simulation"
)

type Postgres struct {
	pool    *pgxpool.Pool
	timeout time.Duration
}

func NewPostgres(ctx context.Context, databaseURL string, timeout time.Duration) (*Postgres, error) {
	cctx, cancel := context.WithTimeout(ctx, timeout)
	defer cancel()
	pool, err := pgxpool.New(cctx, databaseURL)
	if err != nil {
		return nil, fmt.Errorf("open pool: %w", err)
	}
	return &Postgres{pool: pool, timeout: timeout}, nil
}

func (p *Postgres) Close() { p.pool.Close() }

// IsLinked implements authz.LinkChecker.
func (p *Postgres) IsLinked(ctx context.Context, managerID, customerID string) (bool, error) {
	ctx, cancel := context.WithTimeout(ctx, p.timeout)
	defer cancel()
	var linked bool
	err := p.pool.QueryRow(ctx,
		`SELECT EXISTS (SELECT 1 FROM manager_customer_links WHERE manager_id = $1 AND customer_id = $2)`,
		managerID, customerID).Scan(&linked)
	return linked, err
}

// LoadContext reads everything inside one read-only, repeatable-read transaction.
func (p *Postgres) LoadContext(ctx context.Context, customerID string) (customer.Snapshot, error) {
	ctx, cancel := context.WithTimeout(ctx, p.timeout)
	defer cancel()
	tx, err := p.pool.BeginTx(ctx, pgx.TxOptions{IsoLevel: pgx.RepeatableRead, AccessMode: pgx.ReadOnly})
	if err != nil {
		return customer.Snapshot{}, err
	}
	defer func() { _ = tx.Rollback(ctx) }()

	var snap customer.Snapshot
	err = tx.QueryRow(ctx,
		`SELECT customer_id, name, segment, declared_monthly_income_cents, income_as_of, journey_supported, source
		   FROM customers WHERE customer_id = $1`, customerID).
		Scan(&snap.Profile.CustomerID, &snap.Profile.Name, &snap.Profile.Segment,
			&snap.Profile.DeclaredMonthlyIncomeCents, &snap.Profile.IncomeAsOf,
			&snap.Profile.JourneySupported, &snap.Profile.Source)
	if errors.Is(err, pgx.ErrNoRows) {
		return customer.Snapshot{}, customer.ErrNotFound
	}
	if err != nil {
		return customer.Snapshot{}, err
	}

	rows, err := tx.Query(ctx,
		`SELECT contract_id, product, status, balance_cents, balance_as_of, source
		   FROM contracts WHERE customer_id = $1 ORDER BY contract_id`, customerID)
	if err != nil {
		return customer.Snapshot{}, err
	}
	index := map[string]int{}
	var ids []string
	for rows.Next() {
		var c customer.Contract
		if err := rows.Scan(&c.ContractID, &c.Product, &c.Status, &c.BalanceCents, &c.BalanceAsOf, &c.Source); err != nil {
			rows.Close()
			return customer.Snapshot{}, err
		}
		index[c.ContractID] = len(snap.Contracts)
		ids = append(ids, c.ContractID)
		snap.Contracts = append(snap.Contracts, c)
	}
	if err := rows.Err(); err != nil {
		return customer.Snapshot{}, err
	}

	if len(ids) > 0 {
		drows, err := tx.Query(ctx,
			`SELECT debt_id, contract_id, amount_cents, days_overdue, as_of
			   FROM debts WHERE contract_id = ANY($1) ORDER BY debt_id`, ids)
		if err != nil {
			return customer.Snapshot{}, err
		}
		for drows.Next() {
			var d customer.Debt
			var contractID string
			if err := drows.Scan(&d.DebtID, &contractID, &d.AmountCents, &d.DaysOverdue, &d.AsOf); err != nil {
				drows.Close()
				return customer.Snapshot{}, err
			}
			i := index[contractID]
			snap.Contracts[i].Debts = append(snap.Contracts[i].Debts, d)
		}
		if err := drows.Err(); err != nil {
			return customer.Snapshot{}, err
		}
	}

	crows, err := tx.Query(ctx,
		`SELECT condition_id, conditions_version, label, term_months, charges_cents, valid_from, source
		   FROM renegotiation_conditions WHERE valid_from <= now() ORDER BY term_months, condition_id`)
	if err != nil {
		return customer.Snapshot{}, err
	}
	for crows.Next() {
		var c customer.Condition
		if err := crows.Scan(&c.ConditionID, &c.ConditionsVersion, &c.Label, &c.TermMonths, &c.ChargesCents, &c.ValidFrom, &c.Source); err != nil {
			crows.Close()
			return customer.Snapshot{}, err
		}
		snap.Conditions = append(snap.Conditions, c)
	}
	if err := crows.Err(); err != nil {
		return customer.Snapshot{}, err
	}
	return snap, nil
}

// ReadinessFacts reads the official data behind readiness rules R1..R3 in one read-only,
// repeatable-read transaction: journey flag, contracts and the current conditions version.
func (p *Postgres) ReadinessFacts(ctx context.Context, customerID string) (readiness.Facts, error) {
	ctx, cancel := context.WithTimeout(ctx, p.timeout)
	defer cancel()
	tx, err := p.pool.BeginTx(ctx, pgx.TxOptions{IsoLevel: pgx.RepeatableRead, AccessMode: pgx.ReadOnly})
	if err != nil {
		return readiness.Facts{}, err
	}
	defer func() { _ = tx.Rollback(ctx) }()

	var f readiness.Facts
	err = tx.QueryRow(ctx,
		`SELECT journey_supported FROM customers WHERE customer_id = $1`, customerID).Scan(&f.JourneySupported)
	if errors.Is(err, pgx.ErrNoRows) {
		return readiness.Facts{}, readiness.ErrCustomerNotFound
	}
	if err != nil {
		return readiness.Facts{}, err
	}

	rows, err := tx.Query(ctx,
		`SELECT contract_id, status, balance_as_of FROM contracts WHERE customer_id = $1 ORDER BY contract_id`, customerID)
	if err != nil {
		return readiness.Facts{}, err
	}
	for rows.Next() {
		var c readiness.ContractFact
		if err := rows.Scan(&c.ContractID, &c.Status, &c.BalanceAsOf); err != nil {
			rows.Close()
			return readiness.Facts{}, err
		}
		f.Contracts = append(f.Contracts, c)
	}
	rows.Close()
	if err := rows.Err(); err != nil {
		return readiness.Facts{}, err
	}

	// Current version: the one of the newest condition valid now (ties: greater version).
	err = tx.QueryRow(ctx,
		`SELECT conditions_version FROM renegotiation_conditions
		  WHERE valid_from <= now() ORDER BY valid_from DESC, conditions_version DESC LIMIT 1`).
		Scan(&f.ConditionsVersion)
	switch {
	case errors.Is(err, pgx.ErrNoRows):
		f.HasActiveConditions = false
	case err != nil:
		return readiness.Facts{}, err
	default:
		f.HasActiveConditions = true
	}
	return f, tx.Commit(ctx)
}

// SimulationFacts reads the official data behind the simulation in one read-only,
// repeatable-read transaction: journey flag, the customer's contract and the conditions
// of the current version that are valid now.
func (p *Postgres) SimulationFacts(ctx context.Context, customerID, contractID string) (simulation.Facts, error) {
	ctx, cancel := context.WithTimeout(ctx, p.timeout)
	defer cancel()
	tx, err := p.pool.BeginTx(ctx, pgx.TxOptions{IsoLevel: pgx.RepeatableRead, AccessMode: pgx.ReadOnly})
	if err != nil {
		return simulation.Facts{}, err
	}
	defer func() { _ = tx.Rollback(ctx) }()

	var f simulation.Facts
	err = tx.QueryRow(ctx,
		`SELECT journey_supported FROM customers WHERE customer_id = $1`, customerID).Scan(&f.JourneySupported)
	if errors.Is(err, pgx.ErrNoRows) {
		return simulation.Facts{}, simulation.ErrCustomerNotFound
	}
	if err != nil {
		return simulation.Facts{}, err
	}

	err = tx.QueryRow(ctx,
		`SELECT contract_id, status, balance_cents, balance_as_of
		   FROM contracts WHERE contract_id = $1 AND customer_id = $2`, contractID, customerID).
		Scan(&f.Contract.ContractID, &f.Contract.Status, &f.Contract.BalanceCents, &f.Contract.BalanceAsOf)
	if errors.Is(err, pgx.ErrNoRows) {
		return simulation.Facts{}, simulation.ErrContractNotOwned
	}
	if err != nil {
		return simulation.Facts{}, err
	}

	// Conditions of the current version (newest valid_from, ties: greater version), valid now.
	rows, err := tx.Query(ctx,
		`SELECT condition_id, conditions_version, label, term_months, charges_cents
		   FROM renegotiation_conditions
		  WHERE valid_from <= now()
		    AND conditions_version = (
		          SELECT conditions_version FROM renegotiation_conditions
		           WHERE valid_from <= now() ORDER BY valid_from DESC, conditions_version DESC LIMIT 1)
		  ORDER BY term_months, condition_id`)
	if err != nil {
		return simulation.Facts{}, err
	}
	for rows.Next() {
		var c simulation.Condition
		if err := rows.Scan(&c.ConditionID, &f.ConditionsVersion, &c.Label, &c.TermMonths, &c.ChargesCents); err != nil {
			rows.Close()
			return simulation.Facts{}, err
		}
		f.Conditions = append(f.Conditions, c)
	}
	rows.Close()
	if err := rows.Err(); err != nil {
		return simulation.Facts{}, err
	}
	return f, tx.Commit(ctx)
}
