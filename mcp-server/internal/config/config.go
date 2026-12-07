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
}

// Load reads configuration through getenv (os.Getenv in production) and validates it.
func Load(getenv func(string) string) (Config, error) {
	cfg := Config{
		DatabaseURL: getenv("DATABASE_URL"),
		Port:        valueOr(getenv("MCP_INTERNAL_PORT"), "8081"),
		DBTimeout:   5 * time.Second,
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
	return cfg, nil
}

func valueOr(v, fallback string) string {
	if v == "" {
		return fallback
	}
	return v
}
