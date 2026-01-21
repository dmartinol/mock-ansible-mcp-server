# Multi-stage build for mock-ansible-mcp-server
# Stage 1: Builder - build the Python wheel
FROM python:3.12-slim AS builder

WORKDIR /build

# Install build dependencies
RUN pip install --no-cache-dir build

# Copy source files
COPY pyproject.toml ./
COPY README.md ./
COPY src/ src/

# Build the wheel
RUN python -m build

# Stage 2: Runtime - minimal image with the built wheel
FROM python:3.12-slim

# Create non-root user
RUN useradd -m -u 1000 mcp && \
    mkdir -p /app && \
    chown mcp:mcp /app

WORKDIR /app

# Copy the built wheel from builder stage
COPY --from=builder /build/dist/*.whl ./

# Install the wheel and remove it
RUN pip install --no-cache-dir *.whl && \
    rm *.whl

# Switch to non-root user
USER mcp

# Expose HTTP port for MCP server
EXPOSE 8000

# Set entry point
# Default to stdio transport (for Claude Desktop, local use)
# Override with CMD ["dev", "ansible_mcp.server:mcp", "--server-port", "8000"] for HTTP
ENTRYPOINT ["python", "-m", "ansible_mcp"]

# Add labels for metadata
LABEL maintainer="Daniele Martinoli <dmartino@redhat.com>"
LABEL description="Mock MCP server for Ansible playbook execution"
LABEL version="0.1.0"
