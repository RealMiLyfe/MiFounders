from datetime import datetime, timedelta, timezone

import pytest

from app import tool_executor
from app.tool_executor import ToolExecutionError


def _job(agent_id, agent_version, capability_id, action, data_scope, tool_name=None):
    payload={}
    if tool_name:
        payload["tool_name"]=tool_name
    return {
        "id":"job-1","workspace_id":"workspace-1","agent_id":f"instance-{agent_id}",
        "agent_version":agent_version,"capability_id":capability_id,"action":action,
        "data_scope":data_scope,"status":"running","approval_decision":"approve",
        "reviewer_id":"owner-1","lease_worker_id":"worker-1",
        "lease_expires_at":(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat(),
        "payload":payload,
    }


def _instance(monkeypatch, spec_id, version="1.1.0"):
    monkeypatch.setattr(tool_executor,"one",lambda db,sql,params: {
        "spec_id":spec_id,"spec_version":version,"status":"active"
    })


def test_old_agent_job_version_fails_closed_after_spec_upgrade(monkeypatch):
    _instance(monkeypatch,"chief-strategy","1.1.0")
    job=_job("chief-strategy","1.0.0","division.workflow.draft",
             "draft_division_workflow","workspace_summary")
    with pytest.raises(ToolExecutionError,match="version changed"):
        tool_executor._check_execution_policy(object(),job)


def test_people_agent_cannot_create_workspace_tasks(monkeypatch):
    _instance(monkeypatch,"people","1.1.0")
    job=_job("people","1.1.0","workspace.task.create",
             "create_task","task_context","workspace.task.create")
    with pytest.raises(ToolExecutionError,match="does not hold this capability"):
        tool_executor._check_execution_policy(object(),job)


def test_operations_agent_retains_approved_task_creation_capability(monkeypatch):
    _instance(monkeypatch,"operations","1.1.0")
    job=_job("operations","1.1.0","workspace.task.create",
             "create_task","task_context","workspace.task.create")
    tool=tool_executor._check_execution_policy(object(),job)
    assert tool["id"]=="workspace.task.create"
    assert tool["human_approval_required"] is True
