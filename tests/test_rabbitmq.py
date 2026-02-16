"""Test RabbitMQ broker: connectivity, exchanges, queues, management API."""

import pytest
import pika


@pytest.mark.rabbitmq
class TestRabbitMQConnectivity:
    def test_connect_with_app_credentials(self, rmq_connection):
        assert rmq_connection.is_open

    def test_channel_creation(self, rmq_connection):
        channel = rmq_connection.channel()
        assert channel.is_open
        channel.close()


@pytest.mark.rabbitmq
class TestRabbitMQTopology:
    def test_orders_exchange_exists(self, rmq_connection):
        channel = rmq_connection.channel()
        # exchange_declare with passive=True raises if exchange doesn't exist
        channel.exchange_declare(exchange="orders_exchange", exchange_type="direct", passive=True)
        channel.close()

    def test_dlx_exchange_exists(self, rmq_connection):
        channel = rmq_connection.channel()
        channel.exchange_declare(exchange="dlx_exchange", exchange_type="fanout", passive=True)
        channel.close()

    def test_orders_queue_exists(self, rmq_connection):
        channel = rmq_connection.channel()
        result = channel.queue_declare(queue="orders_queue", passive=True)
        assert result.method.queue == "orders_queue"
        channel.close()

    def test_dead_letter_queue_exists(self, rmq_connection):
        channel = rmq_connection.channel()
        result = channel.queue_declare(queue="dead_letter_queue", passive=True)
        assert result.method.queue == "dead_letter_queue"
        channel.close()

    def test_orders_queue_has_dlx_configured(self, infra, http_client):
        """Verify via management API that orders_queue has dead letter exchange."""
        resp = http_client.get(
            f"{infra.rabbitmq_mgmt_url}/api/queues/{infra.RABBITMQ_VHOST.replace('/', '%2F')}/orders_queue",
            auth=(infra.RABBITMQ_USER, infra.RABBITMQ_PASS),
        )
        assert resp.status_code == 200
        data = resp.json()
        args = data.get("arguments", {})
        assert args.get("x-dead-letter-exchange") == "dlx_exchange"


@pytest.mark.rabbitmq
class TestRabbitMQManagement:
    def test_mgmt_api_accessible(self, infra, http_client):
        resp = http_client.get(
            f"{infra.rabbitmq_mgmt_url}/api/overview",
            auth=(infra.RABBITMQ_USER, infra.RABBITMQ_PASS),
        )
        assert resp.status_code == 200

    def test_vhost_exists(self, infra, http_client):
        resp = http_client.get(
            f"{infra.rabbitmq_mgmt_url}/api/vhosts",
            auth=(infra.RABBITMQ_USER, infra.RABBITMQ_PASS),
        )
        assert resp.status_code == 200
        vhosts = [v["name"] for v in resp.json()]
        assert infra.RABBITMQ_VHOST in vhosts

    def test_app_user_has_permissions(self, infra, http_client):
        vhost_encoded = infra.RABBITMQ_VHOST.replace("/", "%2F")
        resp = http_client.get(
            f"{infra.rabbitmq_mgmt_url}/api/permissions/{vhost_encoded}/{infra.RABBITMQ_USER}",
            auth=(infra.RABBITMQ_USER, infra.RABBITMQ_PASS),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["configure"] == ".*"
        assert data["read"] == ".*"
        assert data["write"] == ".*"
