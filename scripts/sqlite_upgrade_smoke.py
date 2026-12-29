"""Exercise the SQLite upgrade through schema 0012, preserving legacy records and checking new tenant tables."""
from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "migrations"


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="mifounders-upgrade-") as temp_dir:
        db_path = Path(temp_dir) / "upgrade.sqlite3"
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        for version in range(1, 6):
            path = next(MIGRATIONS.glob(f"{version:04d}_*.sql"))
            conn.executescript(path.read_text(encoding="utf-8"))
        conn.execute("INSERT INTO users(id,email,name,password_hash,created_at,email_verified_at) VALUES(?,?,?,?,?,?)", ("u1", "upgrade@example.test", "Upgrade User", "not-a-password", "2026-01-01T00:00:00+00:00", None))
        conn.execute("INSERT INTO organizations(id,name,created_at) VALUES(?,?,?)", ("o1", "Upgrade Org", "2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO memberships(user_id,organization_id,role) VALUES(?,?,?)", ("u1", "o1", "owner"))
        conn.execute("INSERT INTO workspaces(id,organization_id,name,created_at) VALUES(?,?,?,?)", ("w1", "o1", "Upgrade Workspace", "2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO approvals VALUES(?,?,?,?,?,?,?,?,?)", ("a-legacy", "w1", "review", "Existing approval", "pending", "u1", None, "2026-01-01T00:00:00+00:00", None))

        conn.executescript((MIGRATIONS / "0006_planning_and_workflow_drafts.sql").read_text(encoding="utf-8"))
        legacy = conn.execute("SELECT status,workflow_run_id,payload_sha256,expires_at FROM approvals WHERE id='a-legacy'").fetchone()
        assert tuple(legacy) == ("pending", None, None, None)

        conn.execute("INSERT INTO planning_previews(id,workspace_id,requested_by,objective,draft_json,status,expires_at,created_at) VALUES(?,?,?,?,?,'committed',?,?)", ("p1", "w1", "u1", "", '{"model_used":false}', "2026-01-02T00:00:00+00:00", "2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO workflow_runs(id,workspace_id,created_by,source_preview_id,idempotency_key,payload_sha256,state,task_ids_json,created_at,updated_at) VALUES(?,?,?,?,?,?,'planned',?,?,?)", ("r1", "w1", "u1", "p1", "p1", "a" * 64, "[]", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO approvals(id,workspace_id,action,summary,status,requested_by,created_at,workflow_run_id,payload_sha256,expires_at) VALUES(?,?,?,?,?,?,?,?,?,?)", ("a-bound", "w1", "review", "Exact payload only", "pending", "u1", "2026-01-01T00:00:00+00:00", "r1", "a" * 64, "2026-01-02T00:00:00+00:00"))
        conn.executescript((MIGRATIONS / "0007_optional_ai_planning_usage.sql").read_text(encoding="utf-8"))
        conn.execute("INSERT INTO ai_planning_usage(user_id,workspace_id,utc_day,request_count,updated_at) VALUES(?,?,?,?,?)", ("u1", "w1", "2026-01-01", 1, "2026-01-01T00:00:00+00:00"))
        assert conn.execute("SELECT request_count FROM ai_planning_usage WHERE user_id='u1' AND workspace_id='w1'").fetchone()[0] == 1
        conn.execute("INSERT INTO businesses(id,workspace_id,name,stage,created_at) VALUES(?,?,?,?,?)", ("b1", "w1", "Legacy Venture", "idea", "2026-01-01T00:00:00+00:00"))
        conn.executescript((MIGRATIONS / "0008_core_business_operations.sql").read_text(encoding="utf-8"))
        conn.execute("INSERT INTO contacts(id,workspace_id,name,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?)", ("c1", "w1", "Prospective Customer", "u1", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO opportunities(id,workspace_id,contact_id,name,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?)", ("opp1", "w1", "c1", "Pilot", "u1", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"))
        assert conn.execute("SELECT name,description FROM businesses WHERE id='b1'").fetchone()[:]==('Legacy Venture','')
        assert conn.execute("SELECT contact_id FROM opportunities WHERE id='opp1'").fetchone()[0]=='c1'
        conn.executescript((MIGRATIONS / "0009_projects_and_sops.sql").read_text(encoding="utf-8"))
        conn.execute("INSERT INTO projects(id,workspace_id,name,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?)",("proj1","w1","Upgrade Project","u1","2026-01-01T00:00:00+00:00","2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO sop_documents(id,workspace_id,current_version,status,created_by,created_at,updated_at) VALUES(?,?,1,'draft',?,?,?)",("sop1","w1","u1","2026-01-01T00:00:00+00:00","2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO sop_versions(sop_id,version,title,content,status,authored_by,created_at) VALUES(?,1,?,'Procedure content long enough for migration verification.','draft',?,?)",("sop1","Upgrade SOP","u1","2026-01-01T00:00:00+00:00"))
        conn.executescript((MIGRATIONS / "0010_task_comments.sql").read_text(encoding="utf-8"))
        conn.execute("INSERT INTO tasks(id,workspace_id,title,division_id,created_at,updated_at) VALUES(?,?,?,?,?,?)",("task1","w1","Migration note task","operations-center","2026-01-01T00:00:00+00:00","2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO task_comments(id,task_id,workspace_id,author_id,body,created_at) VALUES(?,?,?,?,?,?)",("note1","task1","w1","u1","Upgrade note","2026-01-01T00:00:00+00:00"))
        assert conn.execute("SELECT body FROM task_comments WHERE id='note1'").fetchone()[0]=='Upgrade note'
        conn.executescript((MIGRATIONS / "0011_milestones_dependencies_history.sql").read_text(encoding="utf-8"))
        conn.execute("INSERT INTO business_milestones(id,workspace_id,business_id,title,created_by,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",("m1","w1","b1","First milestone","u1","2026-01-01T00:00:00+00:00","2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO tasks(id,workspace_id,title,description,division_id,status,priority,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?)",("t-dep","w1","Second task","","operations-center","todo","normal","2026-01-01T00:00:00+00:00","2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO task_dependencies(task_id,depends_on_task_id,workspace_id,created_by,created_at) VALUES(?,?,?,?,?)",("task1","t-dep","w1","u1","2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO project_status_events(id,workspace_id,project_id,from_status,to_status,changed_by,changed_at) VALUES(?,?,?,?,?,?,?)",("pe1","w1","proj1","planned","active","u1","2026-01-01T00:00:00+00:00"))
        assert conn.execute("SELECT title FROM business_milestones WHERE id='m1'").fetchone()[0]=="First milestone"
        assert conn.execute("SELECT depends_on_task_id FROM task_dependencies WHERE task_id='task1'").fetchone()[0]=="t-dep"
        conn.execute("INSERT INTO organization_invitations(id,organization_id,workspace_id,email,role,invited_by,expires_at,created_at) VALUES(?,?,?,?,?,?,?,?)",("inv-old","o1","w1","duplicate@example.test","member","u1","2027-01-01T00:00:00+00:00","2026-01-01T00:00:00+00:00"))
        conn.execute("INSERT INTO organization_invitations(id,organization_id,workspace_id,email,role,invited_by,expires_at,created_at) VALUES(?,?,?,?,?,?,?,?)",("inv-new","o1","w1","Duplicate@Example.test","viewer","u1","2027-01-02T00:00:00+00:00","2026-01-02T00:00:00+00:00"))
        conn.executescript((MIGRATIONS / "0012_pending_invitation_uniqueness.sql").read_text(encoding="utf-8"))
        pending=[row[0] for row in conn.execute("SELECT id FROM organization_invitations WHERE accepted_at IS NULL AND revoked_at IS NULL AND declined_at IS NULL ORDER BY id").fetchall()]
        assert pending==["inv-new"], pending
        assert conn.execute("SELECT revoked_at FROM organization_invitations WHERE id='inv-old'").fetchone()[0]=="2026-01-01T00:00:00+00:00"
        duplicate_rejected=False
        try:
            conn.execute("INSERT INTO organization_invitations(id,organization_id,workspace_id,email,role,invited_by,expires_at,created_at) VALUES(?,?,?,?,?,?,?,?)",("inv-dup","o1","w1","duplicate@example.test","member","u1","2027-01-03T00:00:00+00:00","2026-01-03T00:00:00+00:00"))
        except sqlite3.IntegrityError:
            duplicate_rejected=True
        assert duplicate_rejected
        conn.execute("UPDATE organization_invitations SET revoked_at=? WHERE id='inv-new'",("2026-01-04T00:00:00+00:00",))
        conn.execute("INSERT INTO organization_invitations(id,organization_id,workspace_id,email,role,invited_by,expires_at,created_at) VALUES(?,?,?,?,?,?,?,?)",("inv-fresh","o1","w1","duplicate@example.test","member","u1","2027-01-04T00:00:00+00:00","2026-01-04T00:00:00+00:00"))
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        conn.commit()
        conn.close()
    print("PASS: SQLite upgrade 0001–0005 → 0012 preserves legacy approvals/businesses; planning, AI usage, contacts/opportunities, projects, versioned SOPs, task comments, milestones, dependencies, project history, pending-invitation uniqueness and foreign keys work")


if __name__ == "__main__":
    main()