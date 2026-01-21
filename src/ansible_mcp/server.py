"""Mock Ansible MCP server implementation."""

import json
import os
from typing import Annotated

from fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from .job_manager import JobManager


# Create server instance
mcp = FastMCP(
    name="Mock Ansible MCP Server",
    instructions=(
        "Mock MCP server for testing Ansible playbook execution. "
        "Provides two tools: execute_playbook (creates job) and "
        "get_job_status (monitors job progress)."
    ),
)

# Create job manager
job_manager = JobManager()


async def _execute_playbook_impl(
    playbook_path: Annotated[
        str, Field(description="Filesystem path to the Ansible playbook YAML file")
    ],
) -> str:
    """Execute an Ansible playbook and return a job ID for tracking.

    Validates that the playbook file exists before creating the job.
    The job will transition through states: PENDING → RUNNING → COMPLETED.

    Args:
        playbook_path: Path to the playbook YAML file (.yml or .yaml)

    Returns:
        JSON string with job_id, status, and playbook_path

    Raises:
        FileNotFoundError: If the playbook file doesn't exist
        ValueError: If the path is not a file or not a YAML file
    """
    try:
        job = job_manager.create_job(playbook_path)
        return json.dumps(
            {
                "job_id": job.job_id,
                "status": job.status.value,
                "playbook_path": job.playbook_path,
            }
        )
    except (FileNotFoundError, ValueError) as e:
        return json.dumps({"error": str(e)})


async def _get_job_status_impl(
    job_id: Annotated[str, Field(description="Job ID returned from execute_playbook")],
) -> str:
    """Get the current status of an Ansible playbook execution job.

    Returns job status, timestamps, and completion information.

    Args:
        job_id: The job identifier from execute_playbook

    Returns:
        JSON string with job details: {job_id, status, started_at, completed_at}
        or error if job not found
    """
    job = job_manager.get_job(job_id)

    if job is None:
        return json.dumps({"error": "Job not found", "job_id": job_id})

    return json.dumps(
        {
            "job_id": job.job_id,
            "status": job.status.value,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        }
    )


# Register tools with MCP server
execute_playbook = mcp.tool(
    name="execute_playbook",
    annotations=ToolAnnotations(
        readOnlyHint=False,
        openWorldHint=True,
        idempotentHint=False,
    )
)(_execute_playbook_impl)

get_job_status = mcp.tool(
    name="get_job_status",
    annotations=ToolAnnotations(
        readOnlyHint=True,
        openWorldHint=False,
        idempotentHint=True,
    )
)(_get_job_status_impl)


def main() -> None:
    """Entry point for the MCP server CLI.

    Supports two transport modes:
    - stdio (default): For local CLI and Claude Desktop integration
    - http: For containerized deployments and remote access

    Set MCP_TRANSPORT=http to use streamable HTTP transport on port 8000.
    """
    transport = os.getenv("MCP_TRANSPORT", "stdio").lower()

    if transport == "http":
        # Streamable HTTP transport for network access
        # The MCP endpoint will be available at the root path /
        mcp.run(
            transport="streamable-http",
            host="0.0.0.0",
            port=8000,
        )
    else:
        # Default stdio transport
        mcp.run()


if __name__ == "__main__":
    main()
