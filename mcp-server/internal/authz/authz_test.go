package authz

import (
	"context"
	"errors"
	"testing"
)

type fakeLinks struct {
	linked bool
	err    error
}

func (f fakeLinks) IsLinked(context.Context, string, string) (bool, error) { return f.linked, f.err }

func TestCheck(t *testing.T) {
	boom := errors.New("db down")
	tests := []struct {
		name    string
		links   fakeLinks
		want    Decision
		wantErr bool
	}{
		{"linked manager is allowed", fakeLinks{linked: true}, Allow, false},
		{"unlinked manager is denied", fakeLinks{linked: false}, Deny, false},
		{"lookup failure denies and reports the error", fakeLinks{err: boom}, Deny, true},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			got, err := Check(context.Background(), tc.links, "mgr-001", "cus-001")
			if got != tc.want || (err != nil) != tc.wantErr {
				t.Fatalf("got (%s, %v), want (%s, err=%v)", got, err, tc.want, tc.wantErr)
			}
		})
	}
}
