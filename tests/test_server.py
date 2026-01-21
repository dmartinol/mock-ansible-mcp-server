"""Tests for the mock Ansible MCP server."""

import asyncio
import json
from pathlib import Path

import pytest

from ansible_mcp.job_manager import JobManager, JobStatus
from ansible_mcp import server
from ansible_mcp.server import _execute_playbook_impl, _get_job_status_impl

# Replace the server's job_manager with fast-timing one for tests
server.job_manager = JobManager(pending_delay=0.1, running_delay=0.2)


class TestJobManager:
    """Tests for JobManager class."""

    @pytest.fixture
    def job_manager(self) -> JobManager:
        """Create a JobManager instance for testing with fast timing."""
        return JobManager(pending_delay=0.1, running_delay=0.2)

    @pytest.fixture
    def temp_playbook(self, tmp_path: Path) -> Path:
        """Create a temporary playbook file."""
        playbook = tmp_path / "test_playbook.yml"
        playbook.write_text("---\n- hosts: all\n  tasks:\n    - debug: msg='test'\n")
        return playbook

    @pytest.mark.asyncio
    async def test_create_job_success(self, job_manager: JobManager, temp_playbook: Path) -> None:
        """Test successful job creation."""
        job = job_manager.create_job(str(temp_playbook))

        assert job.job_id is not None
        assert job.playbook_path == str(temp_playbook)
        assert job.status == JobStatus.PENDING
        assert job.started_at is None
        assert job.completed_at is None
        assert job.job_id in job_manager.jobs

        # Wait a bit for cleanup
        await asyncio.sleep(0.1)

    def test_create_job_file_not_found(self, job_manager: JobManager) -> None:
        """Test job creation with non-existent playbook."""
        with pytest.raises(FileNotFoundError, match="Playbook not found"):
            job_manager.create_job("/non/existent/playbook.yml")

    def test_create_job_not_a_file(self, job_manager: JobManager, tmp_path: Path) -> None:
        """Test job creation with directory instead of file."""
        directory = tmp_path / "not_a_file"
        directory.mkdir()

        with pytest.raises(ValueError, match="Path is not a file"):
            job_manager.create_job(str(directory))

    def test_create_job_not_yaml(self, job_manager: JobManager, tmp_path: Path) -> None:
        """Test job creation with non-YAML file."""
        not_yaml = tmp_path / "playbook.txt"
        not_yaml.write_text("not yaml")

        with pytest.raises(ValueError, match="Playbook must be a YAML file"):
            job_manager.create_job(str(not_yaml))

    @pytest.mark.asyncio
    async def test_get_job_success(self, job_manager: JobManager, temp_playbook: Path) -> None:
        """Test retrieving an existing job."""
        job = job_manager.create_job(str(temp_playbook))
        retrieved_job = job_manager.get_job(job.job_id)

        assert retrieved_job is not None
        assert retrieved_job.job_id == job.job_id

        # Wait a bit for cleanup
        await asyncio.sleep(0.1)

    def test_get_job_not_found(self, job_manager: JobManager) -> None:
        """Test retrieving a non-existent job."""
        job = job_manager.get_job("non-existent-id")
        assert job is None

    @pytest.mark.asyncio
    async def test_job_state_transitions(
        self, job_manager: JobManager, temp_playbook: Path
    ) -> None:
        """Test job state transitions from PENDING to RUNNING to COMPLETED."""
        job = job_manager.create_job(str(temp_playbook))

        # Initially PENDING
        assert job.status == JobStatus.PENDING
        assert job.started_at is None

        # After pending_delay (0.1s + margin), should be RUNNING
        await asyncio.sleep(0.15)
        assert job.status == JobStatus.RUNNING
        assert job.started_at is not None
        assert job.completed_at is None

        # After running_delay (0.2s + margin), should be COMPLETED
        await asyncio.sleep(0.25)
        assert job.status == JobStatus.COMPLETED
        assert job.completed_at is not None


class TestMCPServer:
    """Tests for MCP server tools."""

    @pytest.fixture
    def temp_playbook(self, tmp_path: Path) -> Path:
        """Create a temporary playbook file."""
        playbook = tmp_path / "test_playbook.yaml"
        playbook.write_text("---\n- hosts: all\n  tasks:\n    - debug: msg='test'\n")
        return playbook

    @pytest.mark.asyncio
    async def test_execute_playbook_success(self, temp_playbook: Path) -> None:
        """Test execute_playbook tool with valid playbook."""
        result = await _execute_playbook_impl(str(temp_playbook))
        data = json.loads(result)

        assert "job_id" in data
        assert data["status"] == "PENDING"
        assert data["playbook_path"] == str(temp_playbook)

    @pytest.mark.asyncio
    async def test_execute_playbook_file_not_found(self) -> None:
        """Test execute_playbook with non-existent file."""
        result = await _execute_playbook_impl("/non/existent/playbook.yml")
        data = json.loads(result)

        assert "error" in data
        assert "Playbook not found" in data["error"]

    @pytest.mark.asyncio
    async def test_get_job_status_success(self, temp_playbook: Path) -> None:
        """Test get_job_status with valid job ID."""
        # Create a job first
        exec_result = await _execute_playbook_impl(str(temp_playbook))
        exec_data = json.loads(exec_result)
        job_id = exec_data["job_id"]

        # Get status
        status_result = await _get_job_status_impl(job_id)
        status_data = json.loads(status_result)

        assert status_data["job_id"] == job_id
        assert status_data["status"] == "PENDING"
        assert status_data["started_at"] is None
        assert status_data["completed_at"] is None

    @pytest.mark.asyncio
    async def test_get_job_status_not_found(self) -> None:
        """Test get_job_status with invalid job ID."""
        result = await _get_job_status_impl("invalid-job-id")
        data = json.loads(result)

        assert "error" in data
        assert data["error"] == "Job not found"
        assert data["job_id"] == "invalid-job-id"

    @pytest.mark.asyncio
    async def test_job_status_transitions_via_api(self, temp_playbook: Path) -> None:
        """Test job status transitions through the API."""
        # Create job
        exec_result = await _execute_playbook_impl(str(temp_playbook))
        job_id = json.loads(exec_result)["job_id"]

        # Initially PENDING
        status_result = await _get_job_status_impl(job_id)
        data = json.loads(status_result)
        assert data["status"] == "PENDING"

        # After pending_delay (0.1s + margin), should be RUNNING
        await asyncio.sleep(0.15)
        status_result = await _get_job_status_impl(job_id)
        data = json.loads(status_result)
        assert data["status"] == "RUNNING"
        assert data["started_at"] is not None

        # After running_delay (0.2s + margin), should be COMPLETED
        await asyncio.sleep(0.25)
        status_result = await _get_job_status_impl(job_id)
        data = json.loads(status_result)
        assert data["status"] == "COMPLETED"
        assert data["completed_at"] is not None

    @pytest.mark.asyncio
    async def test_tools_registered(self) -> None:
        """Test that tools are properly registered."""
        tools = await server.mcp.get_tools()
        # tools is a list of tool names
        assert "execute_playbook" in tools
        assert "get_job_status" in tools
