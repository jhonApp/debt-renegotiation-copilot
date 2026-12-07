// Package config reads the server configuration from environment variables only.
package config

import (
	"fmt"
	"strconv"
	"time"
)

type Config struct {
	DatabaseURL string
	Port        string
	DBTimeout   time.Duration
	// BalanceMaxAge is the oldest balance_as_of that readiness rule R2 accepts.
	BalanceMaxAge time.Duration
}

// Load reads configuration through getenv (os.Getenv in production) and validates it.
func Load(getenv func(string) string) (Config, error) {
	cfg := Config{
		DatabaseURL: getenv("DATABASE_URL"),
		Port:        valueOr(getenv("MCP_INTERNAL_PORT"), "8081"),
		DBTimeout:   5 * time.Second,

		BalanceMaxAge: 24 * time.Hour,
	}
	if cfg.DatabaseURL == "" {
		return Config{}, fmt.Errorf("DATABASE_URL is required")
	}
	if p, err := strconv.Atoi(cfg.Port); err != nil || p < 1 || p > 65535 {
		return Config{}, fmt.Errorf("MCP_INTERNAL_PORT must be a port number")
	}
	if raw := getenv("DB_TIMEOUT_S"); raw != "" {
		secs, err := strconv.Atoi(raw)
		if err != nil || secs < 1 {
			return Config{}, fmt.Errorf("DB_TIMEOUT_S must be a positive integer")
		}
		cfg.DBTimeout = time.Duration(secs) * time.Second
	}
	if raw := getenv("BALANCE_MAX_AGE_HOURS"); raw != "" {
		hours, err := strconv.Atoi(raw)
		if err != nil || hours < 1 {
			return Config{}, fmt.Errorf("BALANCE_MAX_AGE_HOURS must be a positive integer")
		}
		cfg.BalanceMaxAge = time.Duration(hours) * time.Hour
	}
	return cfg, nil
}

func valueOr(v, fallback string) string {
	if v == "" {
		return fallback
	}
	return v
}
