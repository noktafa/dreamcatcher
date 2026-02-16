"""Test LLM RAG service: health, analysis, summary endpoints."""

import pytest


@pytest.mark.llm
class TestLLMHealth:
    def test_health_endpoint(self, infra, http_client):
        resp = http_client.get(f"{infra.llm_url}/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("healthy", "degraded")
        assert "elasticsearch" in data

    def test_elasticsearch_connected(self, infra, http_client):
        resp = http_client.get(f"{infra.llm_url}/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["elasticsearch"] == "connected"


@pytest.mark.llm
class TestLLMAsk:
    @pytest.mark.timeout(120)
    def test_ask_returns_answer(self, infra, http_client):
        resp = http_client.post(
            f"{infra.llm_url}/api/ask",
            json={"question": "What errors occurred in the last 30 minutes?"},
            timeout=90,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "answer" in data
        assert len(data["answer"]) > 0
        assert "question" in data
        assert "logs_analyzed" in data
        assert "model" in data

    @pytest.mark.timeout(120)
    def test_ask_with_component_question(self, infra, http_client):
        resp = http_client.post(
            f"{infra.llm_url}/api/ask",
            json={"question": "Is the RabbitMQ broker healthy?"},
            timeout=90,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "answer" in data
        assert data["logs_analyzed"] >= 0

    @pytest.mark.timeout(120)
    def test_ask_returns_model_info(self, infra, http_client):
        resp = http_client.post(
            f"{infra.llm_url}/api/ask",
            json={"question": "Give me a quick status update"},
            timeout=90,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["model"] == "gpt-4o"

    def test_ask_empty_question_fails(self, infra, http_client):
        resp = http_client.post(f"{infra.llm_url}/api/ask", json={})
        assert resp.status_code == 422


@pytest.mark.llm
class TestLLMSummary:
    @pytest.mark.timeout(120)
    def test_summary_endpoint(self, infra, http_client):
        resp = http_client.get(f"{infra.llm_url}/api/summary", timeout=90)
        assert resp.status_code == 200
        data = resp.json()
        assert "summary" in data
        assert "period" in data
        assert "total_logs" in data
        assert data["period"] == "last 15 minutes"
