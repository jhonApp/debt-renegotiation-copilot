// Foundation stub: health endpoint only. MCP tools arrive in RF-02..RF-04.
package main

import (
	"encoding/json"
	"log/slog"
	"net"
	"net/http"
	"net/url"
	"os"
	"time"
)

func getenv(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}

// dbReachable checks TCP reachability of DATABASE_URL (no queries in the stub).
func dbReachable(databaseURL string) bool {
	u, err := url.Parse(databaseURL)
	if err != nil || u.Hostname() == "" {
		return false
	}
	port := u.Port()
	if port == "" {
		port = "5432"
	}
	conn, err := net.DialTimeout("tcp", net.JoinHostPort(u.Hostname(), port), 2*time.Second)
	if err != nil {
		return false
	}
	_ = conn.Close()
	return true
}

func main() {
	logger := slog.New(slog.NewJSONHandler(os.Stdout, nil))
	databaseURL := os.Getenv("DATABASE_URL")

	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		if !dbReachable(databaseURL) {
			w.WriteHeader(http.StatusServiceUnavailable)
			_ = json.NewEncoder(w).Encode(map[string]string{"status": "degraded", "service": "mcp-server", "error_code": "DB_UNAVAILABLE"})
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]string{"status": "ok", "service": "mcp-server", "version": "0.0.0"})
	})

	addr := ":" + getenv("MCP_INTERNAL_PORT", "8081")
	logger.Info("server.start", "component", "go", "addr", addr)
	if err := http.ListenAndServe(addr, mux); err != nil {
		logger.Error("server.stop", "component", "go", "error_code", "LISTEN_FAILED")
		os.Exit(1)
	}
}
