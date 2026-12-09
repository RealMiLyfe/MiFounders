"""Narrow, approval-bound tool dispatcher for MiFounders.

Only tools declared in app/agents/tool_registry.json are executable here.
Every execution is idempotent by job_id and re-checks agent/capability grants.
"""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import json, uuid
from app.db import connect, one
from app.divisions import DIVISIONS
from app.division_workflows import WORKFLOW_BY_ID
from app.agent_job_store import _json, _now

ROOT=Path(__file__).resolve().parent
AGENT_SPECS=json.loads((ROOT/"agents"/"founding_agents.json").read_text(encoding="utf-8"))
CAPABILITIES=json.loads((ROOT/"agents"/"capability_catalog.json").read_text(encoding="utf-8"))
TOOLS=json.loads((ROOT/"agents"/"tool_registry.json").read_text(encoding="utf-8"))
SPEC_BY_ID={x["id"]:x for x in AGENT_SPECS}
CAPABILITY_BY_ID={x["id"]:x for x in CAPABILITIES}
TOOL_BY_ID={x["id"]:x for x in TOOLS}
DIVISION_IDS={x["id"] for x in DIVISIONS}

class ToolExecutionError(ValueError):
    def __init__(self, code: str, message: str, *, retryable: bool=False):
        super().__init__(message); self.code=code; self.retryable=retryable

def _receipt(db, workspace_id, job_id):
    row=one(db,"SELECT result_json FROM agent_tool_executions WHERE workspace_id=? AND job_id=?",(workspace_id,job_id))
    return json.loads(row["result_json"]) if row else None

def _validate_arguments(tool, arguments):
    if not isinstance(arguments,dict): raise ToolExecutionError("invalid_arguments","Tool arguments must be an object.")
    allowed=set(tool["arguments"]["allowed"]); required=set(tool["arguments"]["required"])
    if set(arguments)-allowed or not required.issubset(arguments):
        raise ToolExecutionError("invalid_arguments","Tool arguments do not match the registered schema.")
    return arguments

def _check_execution_policy(db, job):
    if job.get("status")!="running" or job.get("approval_decision")!="approve" or not job.get("reviewer_id"):
        raise ToolExecutionError("approval_required","Only independently approved, claimed jobs may execute.")
    instance=one(db,"SELECT spec_id,spec_version,status FROM agents WHERE id=? AND workspace_id=?",(job["agent_id"],job["workspace_id"]))
    if not instance or instance["status"]!="active":
        raise ToolExecutionError("agent_inactive","The assigned agent is missing or inactive.")
    spec=SPEC_BY_ID.get(instance["spec_id"]); capability=CAPABILITY_BY_ID.get(job["capability_id"])
    if not spec or instance["spec_version"]!=job["agent_version"] or spec["version"]!=job["agent_version"]:
        raise ToolExecutionError("agent_version_mismatch","The assigned agent version changed after the job was created.")
    if job["capability_id"] not in spec.get("capability_grants",[]):
        raise ToolExecutionError("capability_not_granted","The assigned agent does not hold this capability.")
    if not capability or job["action"] not in capability.get("allowed_actions",[]) or job["data_scope"] not in capability.get("allowed_data_scopes",[]):
        raise ToolExecutionError("capability_policy_denied","The action or data scope is outside the capability catalog.")
    if job["action"] not in capability.get("human_review_required_actions",[]):
        raise ToolExecutionError("approval_policy_missing","Tool actions must be explicitly configured to require human review.")
    if not job.get("lease_worker_id") or not job.get("lease_expires_at") or job["lease_expires_at"]<=_now():
        raise ToolExecutionError("worker_lease_expired","A live worker lease is required.")
    expected_tool_id="division.workflow.draft" if job["action"]=="draft_division_workflow" else job.get("payload",{}).get("tool_name")
    tool=TOOL_BY_ID.get(expected_tool_id)
    if not tool or tool["action"]!=job["action"] or not tool.get("human_approval_required"):
        raise ToolExecutionError("tool_not_allowlisted","No matching registered tool is allowed for this action.")
    if tool["data_scope"]!=job["data_scope"]:
        raise ToolExecutionError("tool_scope_mismatch","Tool data scope does not match the approved job.")
    return tool

def _draft_division(job, arguments):
    workflow=WORKFLOW_BY_ID.get(arguments.get("workflow_id"))
    if not workflow or workflow["division_id"]!=arguments.get("division_id"):
        raise ToolExecutionError("workflow_not_found","The approved workflow definition is not available.")
    if arguments.get("workflow_version")!=workflow["version"]:
        raise ToolExecutionError("workflow_version_mismatch","The workflow definition changed after approval.")
    if not isinstance(arguments.get("objective"),str) or len(arguments["objective"].strip())<5:
        raise ToolExecutionError("invalid_objective","A valid objective is required.")
    return {
        "kind":"division_workflow_draft","workflow_id":workflow["id"],"workflow_version":workflow["version"],
        "division_id":workflow["division_id"],"workflow_name":workflow["name"],
        "objective":arguments["objective"].strip(),
        "steps":[{"order":i+1,"instruction":step,"status":"draft"} for i,step in enumerate(workflow["steps"])],
        "expected_outputs":workflow["outputs"],"inputs":arguments.get("inputs",{}),
        "execution_note":"Deterministic workflow draft only. No model was called and no external action was taken."
    }

def _create_task(db, job, arguments):
    title=arguments.get("title")
    description=arguments.get("description","")
    division_id=arguments.get("division_id")
    priority=arguments.get("priority","normal")
    due_date=arguments.get("due_date")
    assigned_to=arguments.get("assigned_to")
    if not isinstance(title,str) or not 2<=len(title.strip())<=200:
        raise ToolExecutionError("invalid_task_title","Task title must be 2–200 characters.")
    if not isinstance(description,str) or len(description)>4000:
        raise ToolExecutionError("invalid_task_description","Task description must be at most 4,000 characters.")
    if division_id not in DIVISION_IDS:
        raise ToolExecutionError("invalid_division","Unknown task division.")
    if priority not in {"low","normal","high"}:
        raise ToolExecutionError("invalid_priority","Task priority must be low, normal, or high.")
    if due_date:
        try: datetime.strptime(due_date,"%Y-%m-%d")
        except (TypeError,ValueError): raise ToolExecutionError("invalid_due_date","Due date must use YYYY-MM-DD.")
    workspace=one(db,"SELECT organization_id FROM workspaces WHERE id=?",(job["workspace_id"],))
    if not workspace: raise ToolExecutionError("workspace_missing","Workspace no longer exists.")
    if assigned_to and not one(db,"SELECT user_id FROM memberships WHERE organization_id=? AND user_id=?",(workspace["organization_id"],assigned_to)):
        raise ToolExecutionError("invalid_assignee","Assignee must be a member of this organization.")
    task_id=str(uuid.uuid4()); stamp=_now()
    db.execute("INSERT INTO tasks(id,workspace_id,title,description,division_id,status,priority,assigned_agent_id,created_at,updated_at,due_date,assigned_to) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        (task_id,job["workspace_id"],title.strip(),description.strip(),division_id,"todo",priority,None,stamp,stamp,due_date,assigned_to))
    db.execute("INSERT INTO audit_events VALUES(?,?,?,?,?,?,?)",
        (str(uuid.uuid4()),workspace["organization_id"],job["workspace_id"],job["requested_by"],"agent_tool.task_created",
         json.dumps({"job_id":job["id"],"task_id":task_id,"tool_id":"workspace.task.create","payload_sha256":job["payload_sha256"]},separators=(",",":")),stamp))
    return {"kind":"task_created","task_id":task_id,"workspace_id":job["workspace_id"],"title":title.strip(),
            "division_id":division_id,"status":"todo","priority":priority,"due_date":due_date,"assigned_to":assigned_to}

def execute_approved_job(workspace_id, job_id, *, worker_id):
    """Execute one approved allowlisted job and atomically persist its idempotency receipt."""
    with connect() as db:
        row=one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id))
        if not row: raise ToolExecutionError("job_not_found","Job not found.")
        job=dict(row); job["payload"]=json.loads(job.pop("payload_json"))
        if job.get("lease_worker_id")!=worker_id:
            raise ToolExecutionError("worker_identity_mismatch","This worker does not hold the job lease.")
        tool=_check_execution_policy(db,job)
        existing=_receipt(db,workspace_id,job_id)
        if existing is not None: return existing
        arguments=_validate_arguments(tool,job["payload"] if job["action"]=="draft_division_workflow" else job["payload"].get("arguments"))
        if tool["id"]=="division.workflow.draft":
            result=_draft_division(job,arguments)
        elif tool["id"]=="workspace.task.create":
            result=_create_task(db,job,arguments)
        else:
            raise ToolExecutionError("tool_not_implemented","Registered tool has no executor.")
        db.execute("INSERT INTO agent_tool_executions(id,workspace_id,job_id,tool_name,tool_version,result_json,created_at) VALUES(?,?,?,?,?,?,?)",
            (str(uuid.uuid4()),workspace_id,job_id,tool["id"],tool["version"],_json(result),_now()))
        return result
