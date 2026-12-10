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

def test_metered_agent_tool_is_registered_and_granted_to_all_founders():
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
    required_grants = {"agent.model.execute", "workspace.tasks.read",
                       "workspace.projects.read", "workspace.sops.read"}
    assert all(required_grants.issubset(set(agent["capability_grants"])) for agent in agents)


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
