"""Test queue consumer: message processing, DB writes, retry behavior."""

import time

import pytest
from utils.data_generators import random_order, unique_customer_id


@pytest.mark.consumer
class TestConsumerProcessing:
    def test_order_processed_within_timeout(self, infra, http_client):
        """Submit an order and verify it reaches the database via the consumer."""
        cid_header = f"consumer-test-{int(time.time())}"
        order = random_order(customer_id=unique_customer_id())

        resp = http_client.post(
            f"{infra.lb_url}/api/orders",
            json=order,
            headers={"X-Correlation-ID": cid_header},
        )
        assert resp.status_code == 202
        cid = resp.json()["correlation_id"]

        # Poll for the order to be processed
        processed = False
        for _ in range(10):
            time.sleep(2)
            resp = http_client.get(f"{infra.lb_url}/api/orders/{cid}")
            if resp.status_code == 200:
                data = resp.json()
                assert data["status"] == "PROCESSED"
                assert data["customer_id"] == order["customer_id"]
                assert float(data["amount"]) == order["amount"]
                processed = True
                break

        assert processed, f"Order {cid} was not processed within 20 seconds"

    def test_multiple_orders_processed(self, infra, http_client, pg_connection):
        """Submit multiple orders and verify all are processed."""
        cids = []
        for _ in range(5):
            order = random_order(customer_id=unique_customer_id())
            resp = http_client.post(f"{infra.lb_url}/api/orders", json=order)
            assert resp.status_code == 202
            cids.append(resp.json()["correlation_id"])

        time.sleep(10)

        cur = pg_connection.cursor()
        for cid in cids:
            cur.execute("SELECT status FROM orders WHERE correlation_id = %s", (cid,))
            row = cur.fetchone()
            assert row is not None, f"Order {cid} not found in database"
            assert row[0] == "PROCESSED"
        cur.close()


@pytest.mark.consumer
class TestConsumerService:
    def test_consumer_systemd_active(self, infra):
        from utils.ssh_client import ssh_service_active
        assert ssh_service_active(infra.CONSUMER_PUBLIC_IP, "consumer")

    def test_consumer_log_file_exists(self, infra):
        from utils.ssh_client import ssh_exec
        exit_code, _, _ = ssh_exec(infra.CONSUMER_PUBLIC_IP, "test -f /var/log/consumer/consumer.log")
        assert exit_code == 0, "Consumer log file not found"

    def test_consumer_log_is_json(self, infra):
        from utils.ssh_client import ssh_exec
        exit_code, stdout, _ = ssh_exec(
            infra.CONSUMER_PUBLIC_IP,
            "tail -1 /var/log/consumer/consumer.log"
        )
        if exit_code == 0 and stdout:
            import json
            try:
                json.loads(stdout)
            except json.JSONDecodeError:
                pytest.fail("Consumer log is not valid JSON")
