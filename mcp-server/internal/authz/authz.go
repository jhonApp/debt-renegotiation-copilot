// Package authz enforces manager <-> customer authorization (ADR-008, security T3).
package authz

import "context"

// LinkChecker answers whether a manager is linked to a customer.
type LinkChecker interface {
	IsLinked(ctx context.Context, managerID, customerID string) (bool, error)
}

// Decision is the outcome recorded in logs: "allow" or "deny".
type Decision string

const (
	Allow Decision = "allow"
	Deny  Decision = "deny"
)

// Check returns Allow only when a link exists. A lookup failure returns an error and Deny.
// An unknown customer yields Deny, so callers cannot tell "unlinked" from "does not exist".
func Check(ctx context.Context, lc LinkChecker, managerID, customerID string) (Decision, error) {
	linked, err := lc.IsLinked(ctx, managerID, customerID)
	if err != nil {
		return Deny, err
	}
	if !linked {
		return Deny, nil
	}
	return Allow, nil
}
