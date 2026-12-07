package mcptools

import "github.com/modelcontextprotocol/go-sdk/mcp"

const ServerName = "debt-renegotiation-copilot-mcp"

// NewServer creates the MCP server with the tools of this feature registered. The readiness tool
// (RF-03) is registered only when its dependencies are given, so a server built without them
// still exposes just get_customer_context.
func NewServer(d Deps, readiness ...*ReadinessDeps) *mcp.Server {
	s := mcp.NewServer(&mcp.Implementation{Name: ServerName, Version: "0.1.0"}, nil)
	s.AddTool(d.tool(), d.handle)
	for _, r := range readiness {
		if r != nil {
			s.AddTool(r.tool(), r.handle)
		}
	}
	return s
}
