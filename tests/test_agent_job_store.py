import pytest


class _FakeDB:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, *args, **kwargs):
        raise AssertionError("a conflicting idempotency replay must not insert a job")


@pytest.mark.parametrize(
    "field,new_value",
    [
        ("agent_version", "1.1.0"),
        ("data_scope", "different_scope"),
        ("requested_by", "different-user"),
    ],
)
def test_idempotency_key_is_bound_to_agent_spec_scope_and_requester(monkeypatch, field, new_value):
    # Import after test_app.py has configured its isolated database path.
    from app import agent_job_store
    from app.agent_job_store import JobStoreError
    existing = {
        "payload_sha256": "same-payload-hash",
        "agent_id": "agent-instance-1",
        "agent_version": "1.0.0",
        "capability_id": "division.workflow.draft",
        "action": "draft_division_workflow",
        "data_scope": "workspace_summary",
        "requested_by": "founder-1",
    }
    monkeypatch.setattr(agent_job_store, "connect", lambda: _FakeDB())

    def fake_one(db, sql, params):
        if "SELECT m.role" in sql:
            return {"role": "owner"}
        return existing

    monkeypatch.setattr(agent_job_store, "one", fake_one)
    job = {
        "id": "new-job",
        "agent_id": existing["agent_id"],
        "agent_version": existing["agent_version"],
        "capability_id": existing["capability_id"],
        "action": existing["action"],
        "data_scope": existing["data_scope"],
        "requested_by": existing["requested_by"],
        "payload_sha256": existing["payload_sha256"],
        "state": "awaiting_approval",
        "payload": {},
        "created_at": "2026-12-14T00:00:00+00:00",
        "updated_at": "2026-12-14T00:00:00+00:00",
    }
    job[field] = new_value
    with pytest.raises(JobStoreError, match="different job specification or payload"):
        agent_job_store.create_job(job, workspace_id="workspace-1", idempotency_key="stable-key")
