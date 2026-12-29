from unittest.mock import patch
import threading

from app import worker


JOB = {
    "id": "job-12345678",
    "workspace_id": "workspace-1",
    "action": "workspace.task.create",
    "attempt": 1,
}


def test_run_once_renews_lease_and_heartbeat_while_tool_runs():
    started = threading.Event()
    release = threading.Event()

    def execute(*_args, **_kwargs):
        started.set()
        assert release.wait(timeout=2)
        return {"created": True}

    with (
        patch.object(worker, "claim_next_job", return_value=JOB) as claim,
        patch.object(worker, "execute_approved_job", side_effect=execute),
        patch.object(worker, "renew_job_lease") as renew,
        patch.object(worker, "complete_job") as complete,
        patch.object(worker, "fail_job") as fail,
        patch.object(worker, "record_worker_heartbeat") as heartbeat,
    ):
        runner = threading.Thread(
            target=worker.run_once,
            kwargs={"worker_id": "worker-a", "lease_seconds": 30,
                    "heartbeat_interval": 0.01},
        )
        runner.start()
        assert started.wait(timeout=1)
        for _ in range(100):
            if renew.called:
                break
            threading.Event().wait(0.005)
        assert renew.called
        assert heartbeat.call_count >= 2
        release.set()
        runner.join(timeout=2)

    assert not runner.is_alive()
    claim.assert_called_once_with(worker_id="worker-a", lease_seconds=30)
    complete.assert_called_once()
    fail.assert_not_called()


def test_run_once_does_not_complete_after_lease_renewal_is_lost():
    started = threading.Event()
    release = threading.Event()

    def execute(*_args, **_kwargs):
        started.set()
        assert release.wait(timeout=2)
        return {"created": True}

    with (
        patch.object(worker, "claim_next_job", return_value=JOB),
        patch.object(worker, "execute_approved_job", side_effect=execute),
        patch.object(worker, "renew_job_lease", side_effect=worker.JobStoreError("lease lost")),
        patch.object(worker, "complete_job") as complete,
        patch.object(worker, "fail_job") as fail,
        patch.object(worker, "record_worker_heartbeat"),
    ):
        runner = threading.Thread(
            target=worker.run_once,
            kwargs={"worker_id": "worker-a", "lease_seconds": 30,
                    "heartbeat_interval": 0.01},
        )
        runner.start()
        assert started.wait(timeout=1)
        # Let the background pulse observe the rejected lease before tool completion.
        threading.Event().wait(0.05)
        release.set()
        runner.join(timeout=2)

    assert not runner.is_alive()
    complete.assert_not_called()
    fail.assert_called_once()
