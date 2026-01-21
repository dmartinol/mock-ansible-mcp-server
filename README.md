# Mock Ansible MCP Server

A minimal Model Context Protocol (MCP) server that mocks Ansible playbook execution with realistic state transitions. Perfect for testing and development of AI agents that interact with Ansible automation.

## Features

- **Two MCP Tools**:
  - `execute_playbook`: Execute an Ansible playbook and get a job ID
  - `get_job_status`: Monitor job progress by ID
- **Realistic State Transitions**: Jobs progress through PENDING → RUNNING → COMPLETED states with timing delays
- **File Path Validation**: Ensures playbook files exist and are valid YAML before execution
- **Minimal Dependencies**: Built on FastMCP and Pydantic
- **Full Test Coverage**: Comprehensive test suite with async support
- **Docker Support**: Multi-stage containerized builds for easy deployment

## Installation

### From Source

```bash
# Clone the repository
git clone https://github.com/dmartino/mock-ansible-mcp-server.git
cd mock-ansible-mcp-server

# Install in development mode
pip install -e ".[dev]"

# Or using Make
make install
```

### From Container Registry

```bash
# Pull from registry (using podman - default)
podman pull quay.io/dmartino/mock-ansible-mcp-server:latest

# Or using docker
docker pull quay.io/dmartino/mock-ansible-mcp-server:latest

# Or build locally (uses podman by default)
make docker-build
```

## Usage

### Running Locally

```bash
# Run as Python module
python -m ansible_mcp

# Or use the installed command
ansible-mcp

# Or via Make
make run
```

### Running with Containers

Containers support both stdio and HTTP transports:

```bash
# Run with stdio transport (default, requires -i flag)
podman run -i --rm quay.io/dmartino/mock-ansible-mcp-server:latest

# Run with HTTP transport on port 8000
podman run -p 8000:8000 --rm -e MCP_TRANSPORT=http quay.io/dmartino/mock-ansible-mcp-server:latest

# Or using docker
docker run -p 8000:8000 --rm -e MCP_TRANSPORT=http quay.io/dmartino/mock-ansible-mcp-server:latest

# Or using Make targets
make docker-run       # stdio transport
make docker-run-http  # HTTP transport on port 8000
```

**HTTP Transport**: Access the server at `http://localhost:8000` when using `MCP_TRANSPORT=http`.

### Integration with Claude Desktop

Add to your Claude Desktop MCP configuration (`~/Library/Application Support/Claude/claude_desktop_config.json` on macOS):

```json
{
  "mcpServers": {
    "ansible": {
      "command": "python",
      "args": ["-m", "ansible_mcp"]
    }
  }
}
```

Or use the container version with stdio transport (requires `-i` flag):

```json
{
  "mcpServers": {
    "ansible": {
      "command": "podman",
      "args": ["run", "-i", "--rm", "quay.io/dmartino/mock-ansible-mcp-server:latest"]
    }
  }
}
```

## Transport Modes

The server supports two transport modes via the `MCP_TRANSPORT` environment variable:

### stdio (Standard Input/Output) - Default
- **Use case**: Local CLI execution, Claude Desktop integration, MCP clients
- **How it works**: Communication via stdin/stdout pipes
- **Pros**: Standard MCP protocol, direct process communication, no network setup
- **Cons**: Not directly accessible over network

```bash
# Run with stdio transport (default)
python -m ansible_mcp

# In containers (requires -i flag)
podman run -i --rm quay.io/dmartino/mock-ansible-mcp-server:latest
```

### HTTP Transport
- **Use case**: Network access, remote deployments, web clients
- **How it works**: Streamable HTTP server on port 8000
- **Pros**: Network accessible, multiple clients, standard HTTP
- **Cons**: Requires port exposure and network configuration

```bash
# Run with HTTP transport locally
MCP_TRANSPORT=http python -m ansible_mcp

# In containers
podman run -p 8000:8000 --rm -e MCP_TRANSPORT=http quay.io/dmartino/mock-ansible-mcp-server:latest

# Or using Make
make docker-run-http

# Access the MCP endpoint at http://localhost:8000
```

**Note**: For development and debugging with a web UI, you can also use `fastmcp dev src/ansible_mcp/server.py:mcp` which provides an Inspector UI on port 5173.

## MCP Tools

### 1. execute_playbook

Execute an Ansible playbook and return a job ID for tracking.

**Parameters**:
- `playbook_path` (string): Filesystem path to the Ansible playbook YAML file

**Returns**:
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "PENDING",
  "playbook_path": "/path/to/playbook.yml"
}
```

**Error Response**:
```json
{
  "error": "Playbook not found: /path/to/missing.yml"
}
```

### 2. get_job_status

Get the current status of a playbook execution job.

**Parameters**:
- `job_id` (string): Job ID returned from execute_playbook

**Returns** (PENDING):
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "PENDING",
  "started_at": null,
  "completed_at": null
}
```

**Returns** (RUNNING):
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "RUNNING",
  "started_at": "2025-01-21T10:30:15Z",
  "completed_at": null
}
```

**Returns** (COMPLETED):
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "COMPLETED",
  "started_at": "2025-01-21T10:30:15Z",
  "completed_at": "2025-01-21T10:30:22Z"
}
```

**Error Response**:
```json
{
  "error": "Job not found",
  "job_id": "invalid-uuid"
}
```

## State Transition Timeline

Jobs follow a realistic execution timeline (configurable):

1. **T+0s**: Job created in PENDING state
2. **T+2s**: Transitions to RUNNING, `started_at` timestamp set (default: 2 seconds)
3. **T+7s**: Transitions to COMPLETED, `completed_at` timestamp set (default: 2s + 5s = 7 seconds total)

**Default timing**: 7 seconds total (2s pending + 5s running)

**Configurable timing**: You can customize the delays when creating a JobManager:
```python
from ansible_mcp.job_manager import JobManager

# Fast timing for tests
job_manager = JobManager(pending_delay=0.1, running_delay=0.2)

# Slower timing for realistic demos
job_manager = JobManager(pending_delay=5.0, running_delay=10.0)
```

## Development

### Setup Development Environment

```bash
# Install with development dependencies
make install

# Or manually
pip install -e ".[dev]"
```

### Run Tests

```bash
# Run all tests with coverage
make test

# Run specific test by exact name
make test test_execute_playbook_success

# Run tests matching a pattern (substring)
make test test_execute_playbook

# Or manually
pytest tests/ -v --cov=ansible_mcp --cov-report=term-missing
```

### Code Quality

```bash
# Format code
make format

# Lint code
make lint

# Type check
make typecheck

# Run all checks
make check
```

### Docker Workflow

```bash
# Build image
make docker-build

# Push to registry (requires authentication)
make docker-push

# Run container
make docker-run
```

### Customizing Docker Configuration

Override default configuration settings:

```bash
# Use Docker instead of Podman (default is podman)
DOCKER_ENGINE=docker make docker-build

# Use different registry
DOCKER_REGISTRY=docker.io make docker-build

# Use different organization
DOCKER_ORG=myorg make docker-build

# Use specific tag
DOCKER_TAG=v1.0.0 make docker-build

# Combine all
DOCKER_ENGINE=docker DOCKER_REGISTRY=ghcr.io DOCKER_ORG=mycompany DOCKER_TAG=v1.0.0 make docker-build docker-push
```

## Example Usage

```bash
# Create a test playbook
echo "---
- hosts: all
  tasks:
    - debug: msg='Hello from Ansible'
" > test.yml

# Start the server (in one terminal)
python -m ansible_mcp

# In another terminal, use an MCP client to call tools:
# 1. Execute playbook
execute_playbook(playbook_path="test.yml")
# Returns: {"job_id": "abc-123", "status": "PENDING", ...}

# 2. Check status immediately
get_job_status(job_id="abc-123")
# Returns: {"status": "PENDING", "started_at": null, ...}

# 3. Check after 3 seconds
get_job_status(job_id="abc-123")
# Returns: {"status": "RUNNING", "started_at": "2025-01-21T10:30:15Z", ...}

# 4. Check after 8 seconds
get_job_status(job_id="abc-123")
# Returns: {"status": "COMPLETED", "completed_at": "2025-01-21T10:30:22Z", ...}
```

## Architecture

- **FastMCP Framework**: Provides MCP protocol implementation
- **Pydantic Models**: Type-safe job state management
- **Async/Await**: Non-blocking background job state transitions
- **In-Memory Storage**: Jobs stored in dictionary (no persistence needed for mock)
- **Multi-Stage Docker**: Optimized container builds with non-root user

## Project Structure

```
mock-ansible-mcp-server/
├── src/ansible_mcp/
│   ├── __init__.py          # Package initialization
│   ├── __main__.py          # Entry point for python -m
│   ├── server.py            # MCP server and tool implementations
│   └── job_manager.py       # Job state management
├── tests/
│   └── test_server.py       # Test suite
├── Dockerfile               # Container image definition
├── Makefile                 # Development automation
├── pyproject.toml           # Project configuration
├── README.md                # This file
└── CLAUDE.md                # AI development guidelines
```

## Requirements

- Python 3.12+
- FastMCP >= 2.13.3
- Pydantic >= 2.0

## License

MIT

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests and linting: `make check`
5. Submit a pull request

## Support

For issues or questions, please open an issue on GitHub.
