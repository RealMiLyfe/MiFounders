import pytest
from fastapi.testclient import TestClient
from app.agent_runtime import prepare_job
from app.agent_job_store import JobStoreError,claim_job,complete_job,create_job,fail_job,get_job,list_job_events,list_jobs,review_job
from app.main import app

def setup_job(client,gated=True):
    reg=client.post('/api/auth/register',json={'email':'runtime-owner@example.com','password':'Long-unique-password-123!','name':'Runtime Owner','organization_name':'Runtime Workspace'}).json()
    requester=client.get('/api/auth/me').json()['user']['id']
    job=prepare_job(agent_id='chief-strategy',capability_id='task.suggestions.draft',action='draft_task_suggestions',data_scope='task_context',payload={'objective':'Draft work plan'},requested_by=requester,agent_specs=[{'id':'chief-strategy','version':'1.0.0'}],capability_catalog=[{'id':'task.suggestions.draft','allowed_data_scopes':['task_context'],'allowed_actions':['draft_task_suggestions'],'human_review_required_actions':['draft_task_suggestions'] if gated else []}],grants={'chief-strategy':['task.suggestions.draft']})
    return reg,job

def test_persisted_job_approval_lease_and_event_lifecycle(client):
    data,job=setup_job(client)
    with TestClient(app) as reviewer:
        reg=reviewer.post('/api/auth/register',json={'email':'runtime-admin@example.com','password':'Long-unique-password-456!','name':'Runtime Admin','organization_name':'Other Org'}).json()
        reviewer_id=reviewer.get('/api/auth/me').json()['user']['id']
        from app.db import connect
        with connect() as db:
            org=db.execute('SELECT organization_id FROM workspaces WHERE id=?',(data['workspace_id'],)).fetchone()['organization_id']
            db.execute("INSERT INTO memberships(user_id,organization_id,role) VALUES(?,?,'admin')",(reviewer_id,org))
    saved=create_job(job,workspace_id=data['workspace_id'],idempotency_key='request-001')
    assert saved['status']=='awaiting_approval' and saved['approval'] is None
    assert create_job(job,workspace_id=data['workspace_id'],idempotency_key='request-001')['id']==job['id']
    with pytest.raises(JobStoreError,match='Requester'):
        review_job(data['workspace_id'],job['id'],reviewer_id=job['requested_by'],decision='approve')
    approved=review_job(data['workspace_id'],job['id'],reviewer_id=reviewer_id,decision='approve')
    assert approved['status']=='queued' and approved['approval']['payload_sha256']==job['payload_sha256']
    running=claim_job(data['workspace_id'],job['id'],worker_id='worker-a',lease_seconds=30)
    assert running['status']=='running' and running['attempt']==1
    with pytest.raises(JobStoreError,match='worker holding'):
        complete_job(data['workspace_id'],job['id'],worker_id='worker-b',result={'draft':'no'})
    done=complete_job(data['workspace_id'],job['id'],worker_id='worker-a',result={'draft':'approved output'})
    assert done['status']=='succeeded' and done['lease'] is None
    assert [e['event_type'] for e in list_job_events(data['workspace_id'],job['id'])]==['job.created','job.approved','job.claimed','job.succeeded']
    assert list_jobs(data['workspace_id'],status='succeeded')[0]['id']==job['id']
    assert get_job(data['workspace_id'],job['id'])['result']=={'draft':'approved output'}

def test_persisted_job_workspace_scope_and_membership(client):
    data,job=setup_job(client)
    with pytest.raises(JobStoreError,match='not found or requester'):
        create_job(job,workspace_id='not-this-workspace')
    saved=create_job(job,workspace_id=data['workspace_id'])
    assert get_job('other-workspace',saved['id']) is None and list_jobs('other-workspace')==[]

def test_persisted_job_requires_owner_or_admin_reviewer(client):
    data,job=setup_job(client); saved=create_job(job,workspace_id=data['workspace_id'])
    with pytest.raises(JobStoreError,match='owner or admin'):
        review_job(data['workspace_id'],saved['id'],reviewer_id='not-a-reviewer',decision='approve')

def test_expired_lease_reclaim_and_stale_worker_rejected(client):
    data,job=setup_job(client,gated=False); saved=create_job(job,workspace_id=data['workspace_id'])
    claim_job(data['workspace_id'],saved['id'],worker_id='worker-old',lease_seconds=5)
    from app.db import connect
    with connect() as db: db.execute("UPDATE agent_jobs SET lease_expires_at='2000-01-01T00:00:00+00:00' WHERE id=?",(saved['id'],))
    reclaimed=claim_job(data['workspace_id'],saved['id'],worker_id='worker-new',lease_seconds=30)
    assert reclaimed['attempt']==2 and reclaimed['lease']['worker_id']=='worker-new'
    with pytest.raises(JobStoreError,match='worker holding'):
        complete_job(data['workspace_id'],saved['id'],worker_id='worker-old',result={'stale':True})
    assert fail_job(data['workspace_id'],saved['id'],worker_id='worker-new',error_code='test_failure')['status']=='failed'
