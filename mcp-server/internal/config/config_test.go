package config

import (
	"testing"
	"time"
)

func env(m map[string]string) func(string) string { return func(k string) string { return m[k] } }

func TestLoad(t *testing.T) {
	tests := []struct {
		name    string
		env     map[string]string
		wantErr bool
		port    string
		timeout time.Duration
	}{
		{"defaults", map[string]string{"DATABASE_URL": "postgresql://x"}, false, "8081", 5 * time.Second},
		{"custom", map[string]string{"DATABASE_URL": "postgresql://x", "MCP_INTERNAL_PORT": "9000", "DB_TIMEOUT_S": "9"}, false, "9000", 9 * time.Second},
		{"missing database url", map[string]string{}, true, "", 0},
		{"bad port", map[string]string{"DATABASE_URL": "x", "MCP_INTERNAL_PORT": "abc"}, true, "", 0},
		{"bad timeout", map[string]string{"DATABASE_URL": "x", "DB_TIMEOUT_S": "0"}, true, "", 0},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			cfg, err := Load(env(tc.env))
			if (err != nil) != tc.wantErr {
				t.Fatalf("err = %v, wantErr %v", err, tc.wantErr)
			}
			if err == nil && (cfg.Port != tc.port || cfg.DBTimeout != tc.timeout) {
				t.Fatalf("got %+v", cfg)
			}
		})
	}
}

func TestLoad_BalanceMaxAge(t *testing.T) {
	tests := []struct {
		name    string
		value   string
		want    time.Duration
		wantErr bool
	}{
		{"default", "", 24 * time.Hour, false},
		{"custom", "48", 48 * time.Hour, false},
		{"zero", "0", 0, true},
		{"negative", "-1", 0, true},
		{"not a number", "1.5", 0, true},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			cfg, err := Load(env(map[string]string{"DATABASE_URL": "postgresql://x", "BALANCE_MAX_AGE_HOURS": tc.value}))
			if (err != nil) != tc.wantErr {
				t.Fatalf("err = %v, wantErr %v", err, tc.wantErr)
			}
			if err == nil && cfg.BalanceMaxAge != tc.want {
				t.Fatalf("BalanceMaxAge = %v, want %v", cfg.BalanceMaxAge, tc.want)
			}
		})
	}
}
