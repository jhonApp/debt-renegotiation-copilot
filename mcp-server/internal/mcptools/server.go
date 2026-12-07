package mcptools

import "github.com/modelcontextprotocol/go-sdk/mcp"

const ServerName = "debt-renegotiation-copilot-mcp"

// NewServer creates the MCP server with the tools of this feature registered.
func NewServer(d Deps) *mcp.Server {
	s := mcp.NewServer(&mcp.Implementation{Name: ServerName, Version: "0.1.0"}, nil)
	s.AddTool(d.tool(), d.handle)
	return s
}
