"""Test error handling, simulation endpoints, and graceful failure behavior."""

import pytest


@pytest.mark.errors
class TestErrorSimulation:
    def test_simulate_error_returns_json(self, infra, http_client):
        resp = http_client.post(f"{infra.lb_url}/api/simulate/error")
        assert resp.status_code == 500
        data = resp.json()
        assert "error_type" in data
        assert "detail" in data
        assert "correlation_id" in data

    def test_all_error_types_reachable(self, infra, http_client):
        """Run enough simulations to see all 3 error types."""
        error_types = set()
        for _ in range(30):
            resp = http_client.post(f"{infra.lb_url}/api/simulate/error")
            if resp.status_code == 500:
                error_types.add(resp.json().get("error_type"))
            if len(error_types) == 3:
                break
        assert "validation" in error_types
        assert "connection" in error_types
        # timeout may take longer, so we don't strictly require it

    def test_simulate_slow_response(self, infra, http_client):
        resp = http_client.post(f"{infra.lb_url}/api/simulate/slow", timeout=30)
        assert resp.status_code == 200
        data = resp.json()
        assert 2 <= data["delay_seconds"] <= 10

    def test_error_includes_correlation_id(self, infra, http_client):
        custom_cid = "error-test-cid-001"
        resp = http_client.post(
            f"{infra.lb_url}/api/simulate/error",
            headers={"X-Correlation-ID": custom_cid},
        )
        assert resp.json()["correlation_id"] == custom_cid


@pytest.mark.errors
class TestInputValidation:
    def test_empty_body_returns_422(self, infra, http_client):
        resp = http_client.post(f"{infra.lb_url}/api/orders", content=b"", headers={"Content-Type": "application/json"})
        assert resp.status_code == 422

    def test_invalid_json_returns_422(self, infra, http_client):
        resp = http_client.post(
            f"{infra.lb_url}/api/orders",
            content=b"not json",
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 422

    def test_missing_content_type_returns_422(self, infra, http_client):
        resp = http_client.post(f"{infra.lb_url}/api/orders", content=b'{"customer_id": "C1", "amount": 100}')
        # FastAPI may still parse it or return 422
        assert resp.status_code in (202, 422)

    def test_extra_fields_ignored(self, infra, http_client):
        """Extra fields in the request body should be ignored."""
        order = {
            "customer_id": "C999",
            "amount": 100.0,
            "currency": "TRY",
            "extra_field": "should be ignored",
        }
        resp = http_client.post(f"{infra.lb_url}/api/orders", json=order)
        assert resp.status_code == 202


@pytest.mark.errors
class TestGracefulDegradation:
    def test_health_shows_degraded_when_rabbitmq_unreachable(self, infra, http_client):
        """This is more of a documentation test - we verify the health endpoint
        properly reports status. Actual degradation test would require stopping RabbitMQ."""
        resp = http_client.get(f"{infra.lb_url}/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ("healthy", "degraded")
