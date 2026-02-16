"""End-to-end test: full order lifecycle from HTTP request through all services to DB."""

import time

import pytest
from utils.data_generators import random_order, unique_customer_id


@pytest.mark.e2e
class TestFullOrderLifecycle:
    def test_order_flows_through_entire_pipeline(self, infra, http_client, pg_connection):
        """
        Full lifecycle:
        1. POST order to LB → App server
        2. App publishes to RabbitMQ
        3. Consumer reads from RabbitMQ
        4. Consumer writes to PostgreSQL
        5. GET order shows PROCESSED status
        """
        customer = unique_customer_id()
        order = random_order(customer_id=customer)

        # Step 1: Submit order
        resp = http_client.post(f"{infra.lb_url}/api/orders", json=order)
        assert resp.status_code == 202, f"Order submission failed: {resp.text}"
        cid = resp.json()["correlation_id"]

        # Step 2-4: Wait for processing
        time.sleep(8)

        # Step 5: Query order status via API
        resp = http_client.get(f"{infra.lb_url}/api/orders/{cid}")
        assert resp.status_code == 200, f"Order {cid} not found after 8s"
        data = resp.json()
        assert data["status"] == "PROCESSED"
        assert data["customer_id"] == customer
        assert float(data["amount"]) == order["amount"]
        assert data["currency"] == order["currency"]

        # Also verify directly in DB
        cur = pg_connection.cursor()
        cur.execute(
            "SELECT customer_id, amount, currency, status, source_server FROM orders WHERE correlation_id = %s",
            (cid,),
        )
        row = cur.fetchone()
        cur.close()
        assert row is not None, f"Order {cid} not in database"
        assert row[0] == customer
        assert float(row[1]) == order["amount"]
        assert row[2] == order["currency"]
        assert row[3] == "PROCESSED"
        assert row[4] is not None  # source_server should be set

    def test_correlation_id_preserved_in_db(self, infra, http_client, pg_connection):
        """Verify the exact correlation ID from the response ends up in the DB."""
        custom_cid = f"e2e-test-{int(time.time())}"
        order = random_order(customer_id=unique_customer_id())

        resp = http_client.post(
            f"{infra.lb_url}/api/orders",
            json=order,
            headers={"X-Correlation-ID": custom_cid},
        )
        assert resp.status_code == 202
        assert resp.json()["correlation_id"] == custom_cid

        time.sleep(8)

        cur = pg_connection.cursor()
        cur.execute("SELECT correlation_id FROM orders WHERE correlation_id = %s", (custom_cid,))
        row = cur.fetchone()
        cur.close()
        assert row is not None, f"Custom correlation ID {custom_cid} not found in DB"
        assert str(row[0]) == custom_cid

    def test_batch_orders_all_processed(self, infra, http_client, pg_connection):
        """Submit 10 orders and verify all reach the database."""
        cids = []
        for _ in range(10):
            order = random_order(customer_id=unique_customer_id())
            resp = http_client.post(f"{infra.lb_url}/api/orders", json=order)
            assert resp.status_code == 202
            cids.append(resp.json()["correlation_id"])

        time.sleep(15)

        cur = pg_connection.cursor()
        placeholders = ",".join(["%s"] * len(cids))
        cur.execute(f"SELECT COUNT(*) FROM orders WHERE correlation_id IN ({placeholders})", cids)
        count = cur.fetchone()[0]
        cur.close()

        assert count == 10, f"Only {count}/10 orders found in database"


@pytest.mark.e2e
class TestOrderWithLogTracing:
    @pytest.mark.timeout(60)
    def test_order_logs_visible_in_elasticsearch(self, infra, http_client, es_client):
        """Submit order and verify related logs appear in Elasticsearch."""
        custom_cid = f"e2e-log-trace-{int(time.time())}"
        order = random_order()

        resp = http_client.post(
            f"{infra.lb_url}/api/orders",
            json=order,
            headers={"X-Correlation-ID": custom_cid},
        )
        assert resp.status_code == 202

        # Wait for logs to flow through the pipeline
        time.sleep(20)

        # Search for correlation ID in Elasticsearch
        result = es_client.search(
            index="banking-poc-logs-*",
            body={
                "query": {
                    "bool": {
                        "should": [
                            {"match": {"correlation_id": custom_cid}},
                            {"match": {"log_data.correlation_id": custom_cid}},
                            {"match": {"message": custom_cid}},
                        ],
                        "minimum_should_match": 1,
                    }
                },
                "sort": [{"@timestamp": "asc"}],
            },
        )
        total = result["hits"]["total"]["value"]
        assert total >= 1, f"No logs found for correlation_id {custom_cid}"
