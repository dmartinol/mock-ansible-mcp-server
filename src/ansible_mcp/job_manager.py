"""Job state management for mock Ansible MCP server."""

import asyncio
import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    """Status of an Ansible playbook execution job."""

    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class Job(BaseModel):
    """Represents an Ansible playbook execution job."""

    job_id: str = Field(..., description="Unique job identifier (UUID4)")
    playbook_path: str = Field(..., description="Path to the Ansible playbook file")
    status: JobStatus = Field(default=JobStatus.PENDING, description="Current job status")
    started_at: Optional[datetime] = Field(None, description="When the job started running")
    completed_at: Optional[datetime] = Field(None, description="When the job completed")


class JobManager:
    """Manages job creation and state transitions for mock Ansible playbook execution."""

    def __init__(
        self,
        pending_delay: float = 2.0,
        running_delay: float = 5.0,
    ) -> None:
        """Initialize the job manager with empty job storage.

        Args:
            pending_delay: Seconds to wait before transitioning PENDING → RUNNING (default: 2.0)
            running_delay: Seconds to wait before transitioning RUNNING → COMPLETED (default: 5.0)
        """
        self.jobs: dict[str, Job] = {}
        self.pending_delay = pending_delay
        self.running_delay = running_delay

    def create_job(self, playbook_path: str) -> Job:
        """Create a new job for playbook execution.

        Validates the playbook path exists and launches a background task
        to simulate realistic state transitions (PENDING → RUNNING → COMPLETED).

        Args:
            playbook_path: Filesystem path to the Ansible playbook YAML file

        Returns:
            Created Job instance in PENDING state

        Raises:
            FileNotFoundError: If playbook file doesn't exist
            ValueError: If path is not a file or not a YAML file
        """
        self._validate_playbook_path(playbook_path)

        job_id = str(uuid.uuid4())
        job = Job(job_id=job_id, playbook_path=playbook_path, status=JobStatus.PENDING)

        self.jobs[job_id] = job

        # Launch background task to simulate job execution
        asyncio.create_task(self._transition_job(job_id))

        return job

    def get_job(self, job_id: str) -> Optional[Job]:
        """Retrieve a job by its ID.

        Args:
            job_id: The job identifier

        Returns:
            Job instance if found, None otherwise
        """
        return self.jobs.get(job_id)

    async def _transition_job(self, job_id: str) -> None:
        """Background task to simulate job state transitions.

        Transitions: PENDING → RUNNING → COMPLETED with configurable delays

        Args:
            job_id: The job identifier to transition
        """
        job = self.jobs[job_id]

        # PENDING → RUNNING
        await asyncio.sleep(self.pending_delay)
        job.status = JobStatus.RUNNING
        job.started_at = datetime.now(timezone.utc)

        # RUNNING → COMPLETED
        await asyncio.sleep(self.running_delay)
        job.status = JobStatus.COMPLETED
        job.completed_at = datetime.now(timezone.utc)

    def _validate_playbook_path(self, playbook_path: str) -> None:
        """Validate that a playbook path exists and is a valid YAML file.

        Args:
            playbook_path: Path to validate

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If path is not a file or not YAML
        """
        path = Path(playbook_path)

        if not path.exists():
            raise FileNotFoundError(f"Playbook not found: {playbook_path}")

        if not path.is_file():
            raise ValueError(f"Path is not a file: {playbook_path}")

        if not playbook_path.endswith((".yml", ".yaml")):
            raise ValueError(f"Playbook must be a YAML file (.yml or .yaml): {playbook_path}")
