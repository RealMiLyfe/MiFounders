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
SPECIALIST_PLANS=json.loads((ROOT/"agents"/"specialist_plans.json").read_text(encoding="utf-8"))
from app.agent_job_store import _json, _now
from app.agent_model_gateway import generate_agent_output, GatewayUnavailable
from app.agent_delegation import delegate_job, DelegationError, DELEGATION_BY_ID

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
    expected_tool_id={"draft_division_workflow":"division.workflow.draft","generate_model_output":"agent.model.generate"}.get(job["action"],job.get("payload",{}).get("tool_name"))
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

def _bounded_limit(arguments):
    value=arguments.get("limit",20)
    if isinstance(value,bool) or not isinstance(value,int) or not 1<=value<=50:
        raise ToolExecutionError("invalid_limit","Read limit must be an integer from 1 to 50.")
    return value


def _list_tasks(db, job, arguments):
    limit=_bounded_limit(arguments)
    clauses=["workspace_id=?"]; params=[job["workspace_id"]]
    status=arguments.get("status")
    division=arguments.get("division_id")
    if status is not None:
        if not isinstance(status,str) or len(status)>32: raise ToolExecutionError("invalid_status","Task status filter is invalid.")
        clauses.append("status=?"); params.append(status)
    if division is not None:
        if division not in DIVISION_IDS: raise ToolExecutionError("invalid_division","Unknown task division.")
        clauses.append("division_id=?"); params.append(division)
    rows=db.execute("SELECT id,title,description,division_id,status,priority,due_date,assigned_to,created_at,updated_at FROM tasks WHERE "+" AND ".join(clauses)+" ORDER BY updated_at DESC LIMIT ?",tuple(params+[limit])).fetchall()
    return {"kind":"task_list","workspace_id":job["workspace_id"],"items":[dict(row) for row in rows]}


def _list_projects(db, job, arguments):
    limit=_bounded_limit(arguments)
    clauses=["workspace_id=?"]; params=[job["workspace_id"]]
    status=arguments.get("status")
    if status is not None:
        if status not in {"planned","active","blocked","completed","cancelled"}:
            raise ToolExecutionError("invalid_status","Project status filter is invalid.")
        clauses.append("status=?"); params.append(status)
    rows=db.execute("SELECT id,name,description,status,owner_user_id,due_date,created_at,updated_at FROM projects WHERE "+" AND ".join(clauses)+" ORDER BY updated_at DESC LIMIT ?",tuple(params+[limit])).fetchall()
    return {"kind":"project_list","workspace_id":job["workspace_id"],"items":[dict(row) for row in rows]}


def _list_sops(db, job, arguments):
    limit=_bounded_limit(arguments)
    clauses=["d.workspace_id=?"]; params=[job["workspace_id"]]
    status=arguments.get("status")
    if status is not None:
        if status not in {"draft","published","archived"}:
            raise ToolExecutionError("invalid_status","SOP status filter is invalid.")
        clauses.append("d.status=?"); params.append(status)
    rows=db.execute("SELECT d.id,d.current_version,d.status,v.title,d.updated_at FROM sop_documents d LEFT JOIN sop_versions v ON v.sop_id=d.id AND v.version=d.current_version WHERE "+" AND ".join(clauses)+" ORDER BY d.updated_at DESC LIMIT ?",tuple(params+[limit])).fetchall()
    return {"kind":"sop_index","workspace_id":job["workspace_id"],"items":[dict(row) for row in rows]}


def _generate_specialist_plan(job, workflow_id, objective, inputs):
    """Generate a bounded, deterministic role plan; this is policy logic, not model inference."""
    workflow = WORKFLOW_BY_ID.get(workflow_id)
    if not workflow:
        raise ToolExecutionError("workflow_not_found","Cannot generate a specialist plan for an unknown workflow.")
    with connect() as db:
        source = one(db, "SELECT spec_id FROM agents WHERE id=? AND workspace_id=?",
                     (job["agent_id"],job["workspace_id"]))
    if not source:
        raise ToolExecutionError("delegation_source_denied","Orchestrating agent is not active in this workspace.")
    policy = DELEGATION_BY_ID.get(source["spec_id"],{})
    plan = SPECIALIST_PLANS.get(workflow["division_id"],[])
    allowed = set(policy.get("allowed_targets",[]))
    active = {}
    with connect() as db:
        rows=db.execute("SELECT id,spec_id FROM agents WHERE workspace_id=? AND status='active'",
                        (job["workspace_id"],)).fetchall()
        active={row["spec_id"]:row["id"] for row in rows}
    tasks=[]; unavailable=[]
    for target_spec, instruction in plan:
        if target_spec not in allowed:
            continue
        if target_spec not in active:
            unavailable.append(target_spec)
            continue
        context = {
            "division_id": workflow["division_id"],
            "workflow_id": workflow_id,
            "workflow_name": workflow["name"],
            "founder_objective": objective,
            "provided_input_keys": sorted(inputs.keys()) if isinstance(inputs,dict) else [],
            "specialist_instruction": instruction,
            "guardrail": "Use only supplied workspace context. Distinguish facts, assumptions, and unknowns. Do not take external actions."
        }
        tasks.append({
            "agent_spec_id": target_spec,
            "objective": f"{instruction}. Support the division objective: {objective}",
            "context": _json(context),
            "required": True
        })
        if len(tasks)>=4:
            break
    return {
        "kind":"policy_generated_specialist_plan",
        "generator":"division_policy_v1",
        "division_id":workflow["division_id"],
        "workflow_id":workflow_id,
        "generated_by":"deterministic_policy",
        "model_used":False,
        "tasks":tasks,
        "unavailable_specialists":unavailable,
        "note":"Role selection and task framing were generated from the versioned division policy; this is not AI inference."
    }


def _dispatch_specialist_plan(job, specialist_tasks):
    """Create bounded, idempotent child jobs after validating the source role policy."""
    if not isinstance(specialist_tasks,list) or not 1<=len(specialist_tasks)<=4:
        raise ToolExecutionError("invalid_specialist_plan","Specialist plan must contain one to four tasks.")
    with connect() as db:
        parent=one(db,"SELECT spec_id FROM agents WHERE id=? AND workspace_id=?",
                   (job["agent_id"],job["workspace_id"]))
    if not parent:
        raise ToolExecutionError("delegation_source_denied","Orchestrating agent is not active in this workspace.")
    policy=DELEGATION_BY_ID.get(parent["spec_id"],{})
    if not policy or "agent.delegate" not in SPEC_BY_ID.get(parent["spec_id"],{}).get("capability_grants",[]):
        raise ToolExecutionError("delegation_source_denied","Orchestrating agent lacks explicit agent.delegate authorization.")
    allowed_targets=set(policy.get("allowed_targets",[]))
    validated=[]; seen=set()
    for index,item in enumerate(specialist_tasks):
        if not isinstance(item,dict) or set(item)-{"agent_spec_id","objective","context","required"}:
            raise ToolExecutionError("invalid_specialist_plan","Specialist task contains unsupported fields.")
        target=item.get("agent_spec_id"); objective=item.get("objective"); context=item.get("context",""); required=item.get("required",True)
        if target not in allowed_targets or target in seen:
            raise ToolExecutionError("invalid_specialist_target","Specialist target is not allowlisted or is duplicated.")
        if not isinstance(objective,str) or not 5<=len(objective.strip())<=8000:
            raise ToolExecutionError("invalid_specialist_objective","Specialist objective must contain 5–8,000 characters.")
        if not isinstance(context,str) or len(context.encode("utf-8"))>12000:
            raise ToolExecutionError("invalid_specialist_context","Specialist context must be text no larger than 12 KB.")
        if not isinstance(required,bool):
            raise ToolExecutionError("invalid_specialist_required","Specialist required flag must be boolean.")
        seen.add(target); validated.append((index,target,objective.strip(),context,required))
    with connect() as db:
        active={}
        for _,target,_,_,_ in validated:
            row=one(db,"SELECT id FROM agents WHERE workspace_id=? AND spec_id=? AND status='active' ORDER BY created_at LIMIT 1",
                    (job["workspace_id"],target))
            if not row:
                raise ToolExecutionError("specialist_inactive","A selected specialist became inactive before dispatch.")
            active[target]=row["id"]
    created=[]
    for index,target,objective,context,required in validated:
        try:
            child=delegate_job(job["workspace_id"],job["id"],worker_id=job["lease_worker_id"],
                target_agent_id=active[target],capability_id="agent.model.execute",
                action="generate_model_output",data_scope="workspace_summary",
                payload={"arguments":{"objective":objective,"context":context}},
                required=required,idempotency_key=f"orchestration:{job['id']}:{target}")
        except DelegationError as exc:
            raise ToolExecutionError("specialist_delegation_denied",str(exc)) from exc
        created.append({"agent_spec_id":target,**child})
    return created


def execute_approved_job(workspace_id, job_id, *, worker_id):
    """Execute one approved allowlisted job and atomically persist its idempotency receipt."""
    model_job=None
    division_work=None
    with connect() as db:
        row=one(db,"SELECT * FROM agent_jobs WHERE workspace_id=? AND id=?",(workspace_id,job_id))
        if not row: raise ToolExecutionError("job_not_found","Job not found.")
        job=dict(row); job["payload"]=json.loads(job.pop("payload_json"))
        tool=_check_execution_policy(db,job)
        if job.get("lease_worker_id")!=worker_id:
            raise ToolExecutionError("worker_identity_mismatch","This worker does not hold the job lease.")
        existing=_receipt(db,workspace_id,job_id)
        if existing is not None: return existing
        arguments=_validate_arguments(tool,job["payload"] if job["action"]=="draft_division_workflow" else job["payload"].get("arguments"))
        if tool["id"]=="agent.model.generate":
            model_job=job
        elif tool["id"]=="division.workflow.draft":
            result=_draft_division(job,arguments)
            supplied=arguments.get("inputs",{}).get("specialist_tasks") if isinstance(arguments.get("inputs",{}),dict) else None
            if supplied:
                specialist_plan={"kind":"founder_supplied_specialist_plan","generated_by":"founder","model_used":False,"tasks":supplied}
            else:
                specialist_plan=_generate_specialist_plan(job,arguments["workflow_id"],arguments["objective"],arguments.get("inputs",{}))
            division_work=(job,tool,result,specialist_plan)
        else:
            if tool["id"]=="workspace.task.create":
                result=_create_task(db,job,arguments)
            elif tool["id"]=="workspace.task.list":
                result=_list_tasks(db,job,arguments)
            elif tool["id"]=="workspace.project.list":
                result=_list_projects(db,job,arguments)
            elif tool["id"]=="workspace.sop.list":
                result=_list_sops(db,job,arguments)
            else:
                raise ToolExecutionError("tool_not_implemented","Registered tool has no executor.")
            db.execute("INSERT INTO agent_tool_executions(id,workspace_id,job_id,tool_name,tool_version,result_json,created_at) VALUES(?,?,?,?,?,?,?)",
                (str(uuid.uuid4()),workspace_id,job_id,tool["id"],tool["version"],_json(result),_now()))
            return result

    if division_work is not None:
        job,tool,result,specialist_plan=division_work
        result["specialist_plan"]=specialist_plan
        specialist_tasks=specialist_plan.get("tasks",[])
        if specialist_tasks:
            result["specialist_jobs"] = _dispatch_specialist_plan(job,specialist_tasks)
        else:
            result["specialist_jobs"]=[]
            result["specialist_plan"]["dispatch_note"]="No configured specialist is currently active and authorized; the deterministic division draft remains available."
        with connect() as db:
            existing=_receipt(db,workspace_id,job_id)
            if existing is not None: return existing
            db.execute("INSERT INTO agent_tool_executions(id,workspace_id,job_id,tool_name,tool_version,result_json,created_at) VALUES(?,?,?,?,?,?,?)",
                (str(uuid.uuid4()),workspace_id,job_id,tool["id"],tool["version"],_json(result),_now()))
        return result

    # The provider call occurs outside the DB transaction. The gateway persists a
    # job-keyed response receipt together with settlement, so a worker retry can
    # recover the output without a second provider dispatch.
    try:
        result=generate_agent_output(model_job)
    except GatewayUnavailable as exc:
        raise ToolExecutionError("metered_ai_unavailable",str(exc),retryable=False) from exc
    with connect() as db:
        existing=_receipt(db,workspace_id,job_id)
        if existing is not None: return existing
        db.execute("INSERT INTO agent_tool_executions(id,workspace_id,job_id,tool_name,tool_version,result_json,created_at) VALUES(?,?,?,?,?,?,?)",
            (str(uuid.uuid4()),workspace_id,job_id,"agent.model.generate",TOOL_BY_ID["agent.model.generate"]["version"],_json(result),_now()))
    return result
