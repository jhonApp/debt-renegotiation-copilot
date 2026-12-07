package mcptools

import "github.com/modelcontextprotocol/go-sdk/mcp"

const ServerName = "debt-renegotiation-copilot-mcp"

// Registrar adds one tool to the server. Each tool's dependencies implement it, so a server
// built without a tool's dependencies simply does not expose that tool.
type Registrar interface {
	Register(s *mcp.Server)
}

// NewServer creates the MCP server with get_customer_context and the extra tools given
// (validate_decision_readiness from RF-03, simulate_renegotiation from RF-04). A nil
// registrar is skipped.
func NewServer(d Deps, extra ...Registrar) *mcp.Server {
	s := mcp.NewServer(&mcp.Implementation{Name: ServerName, Version: "0.1.0"}, nil)
	s.AddTool(d.tool(), d.handle)
	for _, r := range extra {
		if r != nil {
			r.Register(s)
		}
	}
	return s
}

// Register implements Registrar. A nil receiver registers nothing.
func (d *ReadinessDeps) Register(s *mcp.Server) {
	if d != nil {
		s.AddTool(d.tool(), d.handle)
	}
}
