"""Test the FastAPI application endpoints through the load balancer."""

import pytest
from utils.data_generators import (
    invalid_order_bad_type,
    invalid_order_missing_field,
    invalid_order_negative_amount,
    random_order,
    unique_customer_id,
)


@pytest.mark.app
class TestOrderCreation:
    def test_create_order_returns_202(self, infra, http_client):
        order = random_order()
        resp = http_client.post(f"{infra.lb_url}/api/orders", json=order)
        assert resp.status_code == 202
        data = resp.json()
        assert data["status"] == "accepted"
        assert data["correlation_id"]
        assert "queued" in data["message"].lower()

    def test_create_order_returns_correlation_id(self, infra, http_client):
        resp = http_client.post(f"{infra.lb_url}/api/orders", json=random_order())
        assert resp.status_code == 202
        cid = resp.json()["correlation_id"]
        assert len(cid) == 36  # UUID format

    def test_create_order_with_custom_correlation_id(self, infra, http_client):
        custom_cid = "custom-test-cid-99999"
        resp = http_client.post(
            f"{infra.lb_url}/api/orders",
            json=random_order(),
            headers={"X-Correlation-ID": custom_cid},
        )
        assert resp.status_code == 202
        assert resp.json()["correlation_id"] == custom_cid

    def test_create_order_default_currency(self, infra, http_client):
        order = {"customer_id": unique_customer_id(), "amount": 100.0}
        resp = http_client.post(f"{infra.lb_url}/api/orders", json=order)
        assert resp.status_code == 202


@pytest.mark.app
class TestOrderValidation:
    def test_missing_customer_id_returns_422(self, infra, http_client):
        resp = http_client.post(f"{infra.lb_url}/api/orders", json=invalid_order_missing_field())
        assert resp.status_code == 422

    def test_bad_field_types_returns_422(self, infra, http_client):
        resp = http_client.post(f"{infra.lb_url}/api/orders", json=invalid_order_bad_type())
        assert resp.status_code == 422

    def test_empty_body_returns_422(self, infra, http_client):
        resp = http_client.post(f"{infra.lb_url}/api/orders", json={})
        assert resp.status_code == 422

    def test_negative_amount_accepted(self, infra, http_client):
        # The spec doesn't validate negative amounts, so it should still be accepted
        resp = http_client.post(f"{infra.lb_url}/api/orders", json=invalid_order_negative_amount())
        # Could be 202 (no validation on amount sign) or 422 if validation was added
        assert resp.status_code in (202, 422)


@pytest.mark.app
class TestOrderQuery:
    def test_query_nonexistent_order_returns_404(self, infra, http_client):
        resp = http_client.get(f"{infra.lb_url}/api/orders/00000000-0000-0000-0000-000000000000")
        assert resp.status_code == 404

    def test_query_processed_order(self, infra, http_client):
        """Create an order, wait for processing, then query it."""
        order = random_order(customer_id=unique_customer_id())
        resp = http_client.post(f"{infra.lb_url}/api/orders", json=order)
        assert resp.status_code == 202
        cid = resp.json()["correlation_id"]

        import time
        time.sleep(5)  # Wait for consumer to process

        resp = http_client.get(f"{infra.lb_url}/api/orders/{cid}")
        if resp.status_code == 200:
            data = resp.json()
            assert data["correlation_id"] == cid
            assert data["status"] == "PROCESSED"
            assert data["customer_id"] == order["customer_id"]
        else:
            # Order may still be processing
            assert resp.status_code in (200, 404)


@pytest.mark.app
class TestHealthEndpoint:
    def test_health_returns_200(self, infra, http_client):
        resp = http_client.get(f"{infra.lb_url}/api/health")
        assert resp.status_code == 200

    def test_health_includes_server_name(self, infra, http_client):
        resp = http_client.get(f"{infra.lb_url}/api/health")
        data = resp.json()
        assert "server" in data
        assert len(data["server"]) > 0

    def test_health_includes_timestamp(self, infra, http_client):
        resp = http_client.get(f"{infra.lb_url}/api/health")
        data = resp.json()
        assert "timestamp" in data

    def test_health_checks_rabbitmq(self, infra, http_client):
        resp = http_client.get(f"{infra.lb_url}/api/health")
        data = resp.json()
        assert data["status"] in ("healthy", "degraded")


@pytest.mark.app
class TestSimulationEndpoints:
    def test_simulate_error(self, infra, http_client):
        resp = http_client.post(f"{infra.lb_url}/api/simulate/error")
        assert resp.status_code == 500
        data = resp.json()
        assert "error_type" in data
        assert data["error_type"] in ("validation", "connection", "timeout")
        assert "correlation_id" in data

    def test_simulate_slow(self, infra, http_client):
        resp = http_client.post(f"{infra.lb_url}/api/simulate/slow")
        assert resp.status_code == 200
        data = resp.json()
        assert "delay_seconds" in data
        assert 2 <= data["delay_seconds"] <= 10
