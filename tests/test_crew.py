import socket

import pytest

from launch_studio.crew import build_crew, run_crew
from launch_studio.schemas import Brief, validate_evidence


def test_real_crewai_offline_end_to_end(brief_data, monkeypatch):
    def deny_network(*args, **kwargs):
        raise AssertionError('Offline demo attempted a network connection')

    monkeypatch.setattr(socket.socket, 'connect', deny_network)
    brief = Brief.model_validate(brief_data)
    plan = run_crew(brief)
    validate_evidence(plan, brief)
    assert 'scripted' in plan.title
    assert plan.findings[0].source_id == 'interviews'


def test_three_agents_and_explicit_context(brief_data):
    crew = build_crew(Brief.model_validate(brief_data))
    assert len(crew.agents) == len(crew.tasks) == 3
    assert all(not agent.allow_delegation for agent in crew.agents)
    assert len(crew.tasks[-1].context) == 2
    assert not crew.memory


def test_rejects_fabricated_citations(brief_data):
    from launch_studio.crew import demo_outputs
    brief = Brief.model_validate(brief_data)
    _, plan = demo_outputs(brief)
    plan.findings[0].quote = 'Invented evidence'
    with pytest.raises(ValueError, match='exact quote'):
        validate_evidence(plan, brief)
    _, plan = demo_outputs(brief)
    plan.experiments[0].source_ids = ['unknown-source']
    with pytest.raises(ValueError, match='unknown source'):
        validate_evidence(plan, brief)


def test_live_mode_requires_explicit_credentials(brief_data, monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    with pytest.raises(ValueError):
        build_crew(Brief.model_validate(brief_data), mode='live', model='openai/your-model')
