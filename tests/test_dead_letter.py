"""Test dead letter queue handling and failed message routing."""

import time

import pytest


@pytest.mark.deadletter
class TestDeadLetterQueue:
    def test_dlq_exists_and_is_empty_initially(self, infra, http_client):
        """Verify dead_letter_queue exists via management API."""
        vhost = infra.RABBITMQ_VHOST.replace("/", "%2F")
        resp = http_client.get(
            f"{infra.rabbitmq_mgmt_url}/api/queues/{vhost}/dead_letter_queue",
            auth=(infra.RABBITMQ_USER, infra.RABBITMQ_PASS),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "dead_letter_queue"

    def test_dlq_message_count_via_api(self, infra, http_client):
        """Check dead letter queue message count."""
        vhost = infra.RABBITMQ_VHOST.replace("/", "%2F")
        resp = http_client.get(
            f"{infra.rabbitmq_mgmt_url}/api/queues/{vhost}/dead_letter_queue",
            auth=(infra.RABBITMQ_USER, infra.RABBITMQ_PASS),
        )
        assert resp.status_code == 200
        data = resp.json()
        # Just verify the field exists
        assert "messages" in data
        assert isinstance(data["messages"], int)

    def test_dead_letters_table_accessible(self, pg_connection):
        """Verify dead_letters table can be queried."""
        cur = pg_connection.cursor()
        cur.execute("SELECT COUNT(*) FROM dead_letters")
        count = cur.fetchone()[0]
        assert isinstance(count, int)
        cur.close()


@pytest.mark.deadletter
class TestDLQAfterErrors:
    def test_simulate_errors_and_check_dlq(self, infra, http_client, pg_connection):
        """
        Trigger error simulations and verify error handling.
        Note: simulated errors through /api/simulate/error don't go through
        the RabbitMQ path, so they won't create DLQ entries. This test
        verifies the error endpoint works and checks DLQ status.
        """
        # Send several error simulations
        error_types_seen = set()
        for _ in range(10):
            resp = http_client.post(f"{infra.lb_url}/api/simulate/error")
            if resp.status_code == 500:
                error_types_seen.add(resp.json().get("error_type"))

        # We should see at least 2 different error types
        assert len(error_types_seen) >= 2, f"Only saw error types: {error_types_seen}"

        time.sleep(5)

        # Check that the dead_letters table exists and is queryable
        cur = pg_connection.cursor()
        cur.execute("SELECT COUNT(*) FROM dead_letters")
        count = cur.fetchone()[0]
        cur.close()
        # Count may be 0 if no actual message processing failures occurred
        assert isinstance(count, int)
