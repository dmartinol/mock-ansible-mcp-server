# CLAUDE.md - AI Development Guidelines

This document provides guidelines for AI assistants (like Claude) working on the mock-ansible-mcp-server codebase.

## Project Overview

**Purpose**: A minimal MCP server that mocks Ansible playbook execution with realistic state transitions for testing AI agents.

**Architecture**:
- FastMCP-based server with two tools: `execute_playbook` and `get_job_status`
- Pydantic models for type-safe job state management
- Async background tasks for state transitions (PENDING → RUNNING → COMPLETED)
- In-memory job storage (no persistence needed for mock)

**Key Components**:
- [server.py](src/ansible_mcp/server.py): MCP server implementation with tool definitions
- [job_manager.py](src/ansible_mcp/job_manager.py): Job creation, validation, and state management
- [test_server.py](tests/test_server.py): Comprehensive test suite

## Code Style

### Formatting
- **Formatter**: Ruff (Black-compatible)
- **Line Length**: 100 characters
- **Quote Style**: Double quotes
- **Indentation**: 4 spaces

### Type Hints
- **Required**: All functions must have type hints for parameters and return values
- **Strict Mode**: MyPy strict mode enabled
- Use `typing.Annotated` for parameter metadata (e.g., `Field` descriptions)
- Example:
  ```python
  async def execute_playbook(
      self,
      playbook_path: Annotated[str, Field(description="Path to playbook")],
  ) -> str:
      ...
  ```

### Imports
- **Ordering**: Ruff handles import sorting (stdlib → third-party → local)
- **Style**: One import per line for clarity
- Avoid wildcard imports (`from module import *`)

### Docstrings
- **Format**: Google-style docstrings
- **Required**: All public classes, methods, and functions
- Include Args, Returns, and Raises sections
- Example:
  ```python
  def create_job(self, playbook_path: str) -> Job:
      """Create a new job for playbook execution.

      Args:
          playbook_path: Filesystem path to the Ansible playbook

      Returns:
          Created Job instance in PENDING state

      Raises:
          FileNotFoundError: If playbook file doesn't exist
          ValueError: If path is not a valid YAML file
      """
  ```

## Development Workflow

### Before Making Changes
1. **Read existing code** to understand patterns
2. **Run tests** to ensure baseline: `make test`
3. **Check linting**: `make lint`

### Making Changes
1. **Write tests first** (test-driven development preferred)
2. **Implement the feature** following existing patterns
3. **Add type hints** to all new code
4. **Update docstrings** for modified functions

### Before Committing
1. **Format code**: `make format`
2. **Check linting**: `make lint`
3. **Type check**: `make typecheck`
4. **Run tests**: `make test`
5. **All checks**: `make check` (runs lint, typecheck, test)

## File Organization

### Source Layout
```
src/ansible_mcp/
├── __init__.py          # Package exports: mcp, main, __version__
├── __main__.py          # Module entry point
├── server.py            # MCP server and tools
└── job_manager.py       # Job state management
```

### Test Layout
```
tests/
├── __init__.py
└── test_server.py       # Mirrors src/ structure
```

**Convention**: Test files mirror source structure. Test classes group related tests.

## Testing Strategy

### Framework
- **Pytest** with **pytest-asyncio** for async tests
- **pytest-cov** for coverage reporting
- Target: >80% code coverage

### Test Organization
- **Test Classes**: Group related tests (e.g., `TestJobManager`, `TestAnsibleMCP`)
- **Fixtures**: Use pytest fixtures for common setup (temp files, instances)
- **Naming**: `test_<method>_<scenario>` (e.g., `test_create_job_file_not_found`)

### Async Tests
```python
@pytest.mark.asyncio
async def test_job_state_transitions(...) -> None:
    job = job_manager.create_job(str(temp_playbook))
    await asyncio.sleep(2.5)
    assert job.status == JobStatus.RUNNING
```

### What to Test
- **Happy paths**: Valid inputs and expected outputs
- **Error cases**: FileNotFoundError, ValueError, invalid job IDs
- **State transitions**: Timing and status changes
- **JSON responses**: Tool output format validation

## MCP Patterns

### FastMCP Base Class
```python
class AnsibleMCP(FastMCP):
    def __init__(self) -> None:
        super().__init__(
            name="Mock Ansible MCP Server",
            instructions="Server description..."
        )
```

### Tool Registration
```python
def register_tools(self) -> None:
    tool = Tool.from_function(self.execute_playbook)
    tool.annotations = ToolAnnotations(
        readOnlyHint=False,   # Modifies state
        openWorldHint=True,   # Accepts external paths
        idempotentHint=False, # New job each call
    )
    self.add_tool(tool)
```

### Tool Annotations
- **readOnlyHint**: `True` if tool only reads, `False` if it modifies state
- **openWorldHint**: `True` if tool accepts filesystem/external data
- **idempotentHint**: `True` if repeated calls produce same result

### Async Tools
- **All tools must be async**: `async def tool_name(...) -> str:`
- **Return JSON strings**: Use `json.dumps()` for responses
- **Error handling**: Return error JSON, don't raise exceptions to MCP layer

## State Management

### JobManager Pattern
- **In-memory storage**: `self.jobs: dict[str, Job] = {}`
- **Background tasks**: Use `asyncio.create_task()` for state transitions
- **Validation first**: Check playbook exists before creating job

### State Transitions
```python
async def _transition_job(self, job_id: str) -> None:
    job = self.jobs[job_id]

    # PENDING → RUNNING (2 seconds)
    await asyncio.sleep(2)
    job.status = JobStatus.RUNNING
    job.started_at = datetime.now(timezone.utc)

    # RUNNING → COMPLETED (5 more seconds)
    await asyncio.sleep(5)
    job.status = JobStatus.COMPLETED
    job.completed_at = datetime.now(timezone.utc)
```

## Error Handling

### Validation Before Job Creation
```python
def _validate_playbook_path(self, playbook_path: str) -> None:
    path = Path(playbook_path)
    if not path.exists():
        raise FileNotFoundError(f"Playbook not found: {playbook_path}")
    if not path.is_file():
        raise ValueError(f"Path is not a file: {playbook_path}")
    if not playbook_path.endswith((".yml", ".yaml")):
        raise ValueError(f"Must be YAML file: {playbook_path}")
```

### JSON Error Responses
```python
try:
    job = self.job_manager.create_job(playbook_path)
    return json.dumps({"job_id": job.job_id, ...})
except (FileNotFoundError, ValueError) as e:
    return json.dumps({"error": str(e)})
```

## Docker

### Multi-Stage Build
- **Stage 1 (builder)**: Build Python wheel
- **Stage 2 (runtime)**: Minimal image with wheel installed

### Security
- **Non-root user**: `USER mcp` (UID 1000)
- **Minimal base**: `python:3.12-slim`
- **No dev dependencies**: Only runtime packages in final image

### Build Process
```bash
# Build
docker build -t quay.io/dmartino/mock-ansible-mcp-server:latest .

# Test locally
docker run -it --rm quay.io/dmartino/mock-ansible-mcp-server:latest

# Push
docker push quay.io/dmartino/mock-ansible-mcp-server:latest
```

## Common Development Tasks

### Add a New Tool
1. Define async method in `AnsibleMCP` class
2. Add type hints and docstring
3. Register tool in `register_tools()` with annotations
4. Write tests in `test_server.py`
5. Update [README.md](README.md) with tool documentation

### Modify State Transitions
1. Update `_transition_job()` in [job_manager.py](src/ansible_mcp/job_manager.py:93)
2. Adjust timing or add new states
3. Update tests to match new timing
4. Update [README.md](README.md) state timeline

### Add New Validation
1. Add validation logic to `_validate_playbook_path()` or create new validator
2. Raise appropriate exception (FileNotFoundError, ValueError)
3. Handle exception in tool method
4. Write test case for validation failure

## CI/CD Expectations

### Pre-Push Checks
Before pushing code, these must pass:
```bash
make format    # Auto-format code
make lint      # No lint errors
make typecheck # No type errors
make test      # All tests pass, >80% coverage
```

### Automated CI
Expected CI pipeline:
1. Install dependencies
2. Run `make lint` (must pass)
3. Run `make typecheck` (must pass)
4. Run `make test` (must pass with >80% coverage)
5. Build Docker image
6. Push to registry (on main branch)

## Common Pitfalls

### ❌ Don't
- Don't add dependencies without updating [pyproject.toml](pyproject.toml:24)
- Don't skip type hints
- Don't raise exceptions in MCP tool methods (return error JSON instead)
- Don't use blocking I/O (use async where possible)
- Don't commit without running `make check`

### ✅ Do
- Do follow existing code patterns
- Do write tests for new features
- Do use type hints everywhere
- Do handle errors gracefully (return JSON)
- Do run formatters and linters before committing
- Do keep tools simple and focused
- Do validate inputs before processing

## Useful Commands

```bash
# Development
make install       # Install package in dev mode
make run           # Run server locally
make test          # Run tests with coverage
make check         # Lint, typecheck, and test

# Code Quality
make format        # Format code with ruff
make lint          # Check linting
make typecheck     # Check types with mypy

# Docker
make docker-build  # Build container image
make docker-push   # Push to quay.io/dmartino/mock-ansible-mcp-server
make docker-run    # Run container locally

# Cleanup
make clean         # Remove build artifacts and caches

# Help
make help          # Show all targets
```

## References

- **FastMCP Docs**: https://github.com/jlowin/fastmcp
- **MCP Specification**: https://spec.modelcontextprotocol.io/
- **Pydantic Docs**: https://docs.pydantic.dev/
- **Ruff Docs**: https://docs.astral.sh/ruff/
- **Pytest Async**: https://pytest-asyncio.readthedocs.io/

## Questions?

When in doubt:
1. Check existing code patterns in [server.py](src/ansible_mcp/server.py) and [job_manager.py](src/ansible_mcp/job_manager.py)
2. Look at tests in [test_server.py](tests/test_server.py) for usage examples
3. Run `make check` to validate changes
4. Refer to this document for conventions

Keep changes minimal, focused, and well-tested. This is a mock server - simplicity is key.
