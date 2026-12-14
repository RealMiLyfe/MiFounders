from __future__ import annotations

import pytest


def test_agent_model_output_schema_accepts_bounded_json():
    from app import agent_model_gateway
    result = agent_model_gateway._validated_output(
        '{"summary":"A concise assessment.","recommendations":["Validate demand","Model unit economics"]}'
    )
    assert result == {
        "summary": "A concise assessment.",
        "recommendations": ["Validate demand", "Model unit economics"],
    }


@pytest.mark.parametrize("content", [
    "not-json",
    "[]",
    '{"summary":"","recommendations":[]}',
    '{"summary":"ok","recommendations":"not-a-list"}',
    '{"summary":"ok","recommendations":["x" * 501]}',
])
def test_agent_model_output_schema_rejects_invalid_responses(content):
    from app import agent_model_gateway
    with pytest.raises((ValueError, TypeError)):
        agent_model_gateway._validated_output(content)


def test_agent_model_gateway_is_closed_by_default(monkeypatch):
    from app import agent_model_gateway
    monkeypatch.setenv("MIFOUNDERS_AI_ENABLED", "false")
    with pytest.raises(agent_model_gateway.GatewayUnavailable, match="disabled"):
        agent_model_gateway.generate_agent_output({
            "id": "job-1",
            "workspace_id": "workspace-1",
            "requested_by": "user-1",
            "agent_id": "chief-strategy",
            "payload": {"arguments": {"objective": "Assess the market"}},
        })

def test_metered_agent_tool_is_registered_and_founders_have_role_scoped_grants():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app" / "agents"
    tools = json.loads((root / "tool_registry.json").read_text(encoding="utf-8"))
    capabilities = json.loads((root / "capability_catalog.json").read_text(encoding="utf-8"))
    agents = json.loads((root / "founding_agents.json").read_text(encoding="utf-8"))
    tool = next(item for item in tools if item["id"] == "agent.model.generate")
    capability = next(item for item in capabilities if item["id"] == "agent.model.execute")
    assert tool["human_approval_required"] is True
    assert tool["action"] in capability["allowed_actions"]
    assert tool["data_scope"] in capability["allowed_data_scopes"]
    assert capability["allowed_actions"] == ["generate_model_output"]
    tool_ids = {item["id"] for item in tools}
    capability_ids = {item["id"] for item in capabilities}
    assert {"workspace.task.create", "division.workflow.draft", "agent.model.generate",
            "workspace.task.list", "workspace.project.list", "workspace.sop.list"}.issubset(tool_ids)
    assert {"agent.model.execute", "workspace.tasks.read",
            "workspace.projects.read", "workspace.sops.read"}.issubset(capability_ids)
    assert len(agents) == 12
    assert all(agent["version"] == "1.1.0" for agent in agents)
    for agent in agents:
        grants=set(agent["capability_grants"])
        assert {"division.workflow.draft","agent.model.execute","workspace.tasks.read"}.issubset(grants)
        assert grants.issubset(capability_ids)
    task_writers={agent["id"] for agent in agents if "workspace.task.create" in agent["capability_grants"]}
    assert task_writers == {"chief-strategy","business-architect","operations","ai-workforce-manager","automation-engineer"}
    sop_readers={agent["id"] for agent in agents if "workspace.sops.read" in agent["capability_grants"]}
    assert sop_readers == {"chief-strategy","business-architect","operations","ai-workforce-manager","automation-engineer","governance"}
    assert "workspace.sops.read" not in next(a for a in agents if a["id"]=="people")["capability_grants"]


def test_staging_ai_dispatch_requires_runtime_approval(monkeypatch):
    from app.planning_gateway import settings
    monkeypatch.setenv("MIFOUNDERS_ENV","staging")
    monkeypatch.setenv("MIFOUNDERS_AI_ENABLED","true")
    monkeypatch.setenv("MIFOUNDERS_AI_STAGING_APPROVED","false")
    monkeypatch.setenv("MIFOUNDERS_MODEL_BASE_URL","https://litellm.example.test/v1")
    monkeypatch.setenv("MIFOUNDERS_MODEL_NAME","mifounders-openai-economy")
    monkeypatch.setenv("MIFOUNDERS_MODEL_API_KEY","test-key")
    monkeypatch.setenv("MIFOUNDERS_MODEL_ID","model-openai-economy")
    monkeypatch.setenv("MIFOUNDERS_MODEL_PRICE_VERSION_ID","price-openai-economy-20261210-v2")
    monkeypatch.setenv("MIFOUNDERS_MODEL_TIMEOUT_SECONDS","12")
    monkeypatch.setenv("MIFOUNDERS_AI_DAILY_LIMIT","5")
    assert settings()["enabled"] is False
    monkeypatch.setenv("MIFOUNDERS_AI_STAGING_APPROVED","true")
    assert settings()["enabled"] is True
