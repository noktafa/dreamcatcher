"""Test correlation ID tracing across all services."""

import time

import pytest
from utils.data_generators import random_order, unique_customer_id


@pytest.mark.correlation
class TestCorrelationIDTracing:
    def test_custom_cid_in_response_header(self, infra, http_client):
        cid = "trace-test-header-001"
        resp = http_client.post(
            f"{infra.lb_url}/api/orders",
            json=random_order(),
            headers={"X-Correlation-ID": cid},
        )
        assert resp.headers.get("X-Correlation-ID") == cid

    def test_custom_cid_in_response_body(self, infra, http_client):
        cid = "trace-test-body-001"
        resp = http_client.post(
            f"{infra.lb_url}/api/orders",
            json=random_order(),
            headers={"X-Correlation-ID": cid},
        )
        assert resp.status_code == 202
        assert resp.json()["correlation_id"] == cid

    def test_auto_generated_cid_is_uuid(self, infra, http_client):
        resp = http_client.post(f"{infra.lb_url}/api/orders", json=random_order())
        cid = resp.json()["correlation_id"]
        # UUID v4 format: 8-4-4-4-12 hex chars
        parts = cid.split("-")
        assert len(parts) == 5
        assert len(parts[0]) == 8

    def test_cid_reaches_database(self, infra, http_client, pg_connection):
        cid = f"trace-db-{int(time.time())}"
        order = random_order(customer_id=unique_customer_id())
        resp = http_client.post(
            f"{infra.lb_url}/api/orders",
            json=order,
            headers={"X-Correlation-ID": cid},
        )
        assert resp.status_code == 202

        time.sleep(8)

        cur = pg_connection.cursor()
        cur.execute("SELECT correlation_id FROM orders WHERE correlation_id = %s", (cid,))
        row = cur.fetchone()
        cur.close()
        assert row is not None, f"Correlation ID {cid} not found in DB"

    @pytest.mark.timeout(60)
    def test_cid_in_app_logs(self, infra, http_client, es_client):
        """Verify correlation ID appears in app service logs."""
        cid = f"trace-applog-{int(time.time())}"
        http_client.post(
            f"{infra.lb_url}/api/orders",
            json=random_order(),
            headers={"X-Correlation-ID": cid},
        )

        time.sleep(15)

        result = es_client.search(
            index="banking-poc-logs-*",
            body={
                "query": {
                    "bool": {
                        "must": [
                            {"match": {"component": "app"}},
                        ],
                        "should": [
                            {"match": {"correlation_id": cid}},
                            {"match": {"log_data.correlation_id": cid}},
                        ],
                        "minimum_should_match": 1,
                    }
                }
            },
        )
        assert result["hits"]["total"]["value"] >= 1, f"CID {cid} not found in app logs"

    @pytest.mark.timeout(60)
    def test_cid_in_consumer_logs(self, infra, http_client, es_client):
        """Verify correlation ID appears in consumer service logs."""
        cid = f"trace-consumer-{int(time.time())}"
        http_client.post(
            f"{infra.lb_url}/api/orders",
            json=random_order(),
            headers={"X-Correlation-ID": cid},
        )

        time.sleep(20)

        result = es_client.search(
            index="banking-poc-logs-*",
            body={
                "query": {
                    "bool": {
                        "must": [
                            {"match": {"component": "queue_consumer"}},
                        ],
                        "should": [
                            {"match": {"correlation_id": cid}},
                            {"match": {"log_data.correlation_id": cid}},
                        ],
                        "minimum_should_match": 1,
                    }
                }
            },
        )
        assert result["hits"]["total"]["value"] >= 1, f"CID {cid} not found in consumer logs"
