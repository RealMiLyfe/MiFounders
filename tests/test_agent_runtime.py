import pytest

from app.agent_runtime import (
    RuntimePolicyError, approve_job, claim_job, complete_job, fail_job, prepare_job,
)

AGENTS = [{"id": "chief-strategy", "version": "1.0.0"}]
CAPABILITIES = [
    {
        "id": "workspace.summary.read",
        "allowed_data_scopes": ["workspace_summary"],
        "allowed_actions": ["read_workspace_summary"],
        "human_review_required_actions": [],
    },
    {
        "id": "task.suggestions.draft",
        "allowed_data_scopes": ["task_context"],
        "allowed_actions": ["draft_task_suggestions"],
        "human_review_required_actions": ["draft_task_suggestions"],
    },
]
GRANTS = {
    "chief-strategy": ["workspace.summary.read", "task.suggestions.draft"],
}


def make_job():
    return prepare_job(
        agent_id="chief-strategy",
        capability_id="task.suggestions.draft",
        action="draft_task_suggestions",
        data_scope="task_context",
        payload={"objective": "Prepare a draft plan"},
        requested_by="founder-1",
        agent_specs=AGENTS,
        capability_catalog=CAPABILITIES,
        grants=GRANTS,
    )


def test_prepare_job_requires_human_approval_for_gated_action():
    job = make_job()
    assert job["state"] == "awaiting_approval"
    assert job["approval"] is None
    assert job["lease"] is None


def test_prepare_job_rejects_ungranted_capability():
    with pytest.raises(RuntimePolicyError, match="not been granted"):
        prepare_job(
            agent_id="chief-strategy",
            capability_id="task.suggestions.draft",
            action="draft_task_suggestions",
            data_scope="task_context",
            payload={},
            requested_by="founder-1",
            agent_specs=AGENTS,
            capability_catalog=CAPABILITIES,
            grants={"chief-strategy": []},
        )


def test_prepare_job_rejects_action_or_scope_escalation():
    with pytest.raises(RuntimePolicyError, match="allowlist"):
        prepare_job(
            agent_id="chief-strategy",
            capability_id="workspace.summary.read",
            action="delete_workspace",
            data_scope="workspace_summary",
            payload={},
            requested_by="founder-1",
            agent_specs=AGENTS,
            capability_catalog=CAPABILITIES,
            grants=GRANTS,
        )


def test_approval_requires_separate_human_and_records_payload_hash():
    job = make_job()
    with pytest.raises(RuntimePolicyError, match="separate"):
        approve_job(job, reviewer_id="founder-1", decision="approve")
    approved = approve_job(job, reviewer_id="admin-2", decision="approve", notes="Reviewed")
    assert approved["state"] == "queued"
    assert approved["approval"]["payload_sha256"] == job["payload_sha256"]


def test_rejection_cancels_and_cannot_be_claimed():
    rejected = approve_job(make_job(), reviewer_id="admin-2", decision="reject")
    assert rejected["state"] == "cancelled"
    with pytest.raises(RuntimePolicyError, match="queued"):
        claim_job(rejected, worker_id="worker-1")


def test_worker_lease_and_completion_are_bound_to_claiming_worker():
    queued = approve_job(make_job(), reviewer_id="admin-2", decision="approve")
    running = claim_job(queued, worker_id="worker-1", lease_seconds=30)
    assert running["state"] == "running"
    assert running["attempt"] == 1
    with pytest.raises(RuntimePolicyError, match="holding the active lease"):
        complete_job(running, worker_id="worker-2", result={"ok": True})
    done = complete_job(running, worker_id="worker-1", result={"draft": ["task 1"]})
    assert done["state"] == "succeeded"
    assert done["lease"] is None


def test_worker_failure_is_recorded_without_retrying_automatically():
    queued = approve_job(make_job(), reviewer_id="admin-2", decision="approve")
    running = claim_job(queued, worker_id="worker-1")
    failed = fail_job(running, worker_id="worker-1", error_code="adapter_unavailable")
    assert failed["state"] == "failed"
    assert failed["error_code"] == "adapter_unavailable"
    assert failed["lease"] is None
