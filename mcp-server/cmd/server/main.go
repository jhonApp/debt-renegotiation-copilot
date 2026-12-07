// MCP server entry point: composition root only (ADR-009).
package main

import (
	"context"
	"encoding/json"
	"errors"
	"log/slog"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/modelcontextprotocol/go-sdk/mcp"

	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/config"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/customer"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/mcptools"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/obs"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/readiness"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/repository"
	"github.com/jhonApp/debt-renegotiation-copilot/mcp-server/internal/simulation"
)

// dbReachable checks TCP reachability of DATABASE_URL (the pool itself connects lazily).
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
	cfg, err := config.Load(os.Getenv)
	if err != nil {
		logger.Error("config.invalid", "component", "go", "error_code", "CONFIG_INVALID", "detail", err.Error())
		os.Exit(1)
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	repo, err := repository.NewPostgres(ctx, cfg.DatabaseURL, cfg.DBTimeout)
	if err != nil {
		logger.Error("db.open", "component", "go", "error_code", "DB_UNAVAILABLE")
		os.Exit(1)
	}
	defer repo.Close()

	log := obs.New(os.Stdout)
	server := mcptools.NewServer(
		mcptools.Deps{
			Links:   repo,
			Service: customer.NewService(repo, customer.SystemClock{}),
			Log:     log,
		},
		&mcptools.ReadinessDeps{
			Links:   repo,
			Service: readiness.NewService(repo, customer.SystemClock{}, cfg.BalanceMaxAge),
			Log:     log,
		},
		&mcptools.SimulationDeps{
			Links:   repo,
			Service: simulation.NewService(repo, customer.SystemClock{}, cfg.BalanceMaxAge),
			Log:     log,
		},
	)
	mcpHandler := mcp.NewStreamableHTTPHandler(
		func(*http.Request) *mcp.Server { return server },
		&mcp.StreamableHTTPOptions{Stateless: true, JSONResponse: true},
	)

	mux := http.NewServeMux()
	mux.Handle("/mcp", mcpHandler)
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		if !dbReachable(cfg.DatabaseURL) {
			w.WriteHeader(http.StatusServiceUnavailable)
			_ = json.NewEncoder(w).Encode(map[string]string{"status": "degraded", "service": "mcp-server", "error_code": "DB_UNAVAILABLE"})
			return
		}
		_ = json.NewEncoder(w).Encode(map[string]string{"status": "ok", "service": "mcp-server", "version": "0.1.0"})
	})

	srv := &http.Server{Addr: ":" + cfg.Port, Handler: mux, ReadHeaderTimeout: 5 * time.Second}
	go func() {
		<-ctx.Done()
		shutdownCtx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		_ = srv.Shutdown(shutdownCtx)
	}()
	logger.Info("server.start", "component", "go", "addr", srv.Addr)
	if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
		logger.Error("server.stop", "component", "go", "error_code", "LISTEN_FAILED")
		os.Exit(1)
	}
	logger.Info("server.stop", "component", "go")
}
