"""Mock Ansible MCP Server.

A minimal MCP server for testing Ansible playbook execution with realistic state transitions.
"""

__version__ = "0.1.0"

from .server import main, mcp

__all__ = ["mcp", "main", "__version__"]
