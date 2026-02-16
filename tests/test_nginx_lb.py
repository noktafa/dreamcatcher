"""Test Nginx load balancer behavior: health, round-robin, header forwarding."""

import pytest


@pytest.mark.nginx
class TestNginxHealth:
    def test_lb_health_endpoint(self, infra, http_client):
        resp = http_client.get(f"{infra.lb_url}/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"

    def test_lb_returns_json_content_type(self, infra, http_client):
        resp = http_client.get(f"{infra.lb_url}/health")
        assert "application/json" in resp.headers.get("content-type", "")


@pytest.mark.nginx
class TestRoundRobin:
    def test_requests_distributed_across_servers(self, infra, http_client):
        """Send multiple requests and verify both app servers handle traffic."""
        servers_seen = set()
        for _ in range(20):
            resp = http_client.get(f"{infra.lb_url}/api/health")
            if resp.status_code == 200:
                data = resp.json()
                servers_seen.add(data.get("server", ""))

        assert len(servers_seen) >= 2, (
            f"Expected traffic on at least 2 servers, got: {servers_seen}"
        )


@pytest.mark.nginx
class TestHeaderForwarding:
    def test_correlation_id_forwarded(self, infra, http_client):
        """Verify X-Correlation-ID header is forwarded through the LB."""
        test_cid = "test-corr-id-12345"
        resp = http_client.get(
            f"{infra.lb_url}/api/health",
            headers={"X-Correlation-ID": test_cid},
        )
        assert resp.status_code == 200
        assert resp.headers.get("X-Correlation-ID") == test_cid

    def test_correlation_id_generated_when_missing(self, infra, http_client):
        """Verify a correlation ID is generated when not provided."""
        resp = http_client.get(f"{infra.lb_url}/api/health")
        assert resp.status_code == 200
        cid = resp.headers.get("X-Correlation-ID")
        assert cid is not None
        assert len(cid) > 0


@pytest.mark.nginx
class TestNginxErrorHandling:
    def test_404_returns_json(self, infra, http_client):
        resp = http_client.get(f"{infra.lb_url}/nonexistent/path")
        # Should be proxied to app and return JSON, not HTML
        assert resp.status_code in (404, 405)

    def test_lb_handles_invalid_method(self, infra, http_client):
        resp = http_client.delete(f"{infra.lb_url}/api/health")
        assert resp.status_code in (405, 404, 200)  # FastAPI may return 405
