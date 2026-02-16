import json
import subprocess
import sys
from pathlib import Path

import httpx
import pika
import psycopg2
import pytest
from elasticsearch import Elasticsearch

sys.path.insert(0, str(Path(__file__).parent.parent))
from config import InfraConfig, config


def pytest_addoption(parser):
    parser.addoption("--terraform-dir", default=None, help="Path to terraform/ directory to auto-load IPs")


@pytest.fixture(scope="session")
def infra(request) -> InfraConfig:
    """Session-wide infrastructure config. Auto-loads from terraform if --terraform-dir is given."""
    tf_dir = request.config.getoption("--terraform-dir")
    if tf_dir:
        result = subprocess.run(
            ["terraform", "output", "-json", "droplet_ips"],
            capture_output=True, text=True, cwd=tf_dir,
        )
        if result.returncode == 0:
            tf_output = json.loads(result.stdout)
            return InfraConfig.from_terraform_output(tf_output)
    # Fall back to env vars
    for name, ip in config.all_public_ips.items():
        if not ip:
            pytest.skip(f"Missing IP for {name}. Set env vars or use --terraform-dir")
    return config


@pytest.fixture(scope="session")
def http_client():
    """Shared async HTTP client."""
    with httpx.Client(timeout=30.0) as client:
        yield client


@pytest.fixture(scope="session")
def async_http_client():
    """Shared async HTTP client for async tests."""
    return httpx.AsyncClient(timeout=30.0)


@pytest.fixture(scope="session")
def pg_connection(infra):
    """PostgreSQL connection to the banking_poc database."""
    conn = psycopg2.connect(
        host=infra.POSTGRESQL_PUBLIC_IP,
        port=5432,
        dbname=infra.PG_DB,
        user=infra.PG_USER,
        password=infra.PG_PASS,
    )
    conn.autocommit = True
    yield conn
    conn.close()


@pytest.fixture(scope="session")
def rmq_connection(infra):
    """RabbitMQ connection."""
    credentials = pika.PlainCredentials(infra.RABBITMQ_USER, infra.RABBITMQ_PASS)
    params = pika.ConnectionParameters(
        host=infra.RABBITMQ_PUBLIC_IP,
        port=5672,
        virtual_host=infra.RABBITMQ_VHOST,
        credentials=credentials,
        connection_attempts=3,
        retry_delay=2,
    )
    connection = pika.BlockingConnection(params)
    yield connection
    connection.close()


@pytest.fixture(scope="session")
def es_client(infra):
    """Elasticsearch client."""
    client = Elasticsearch(infra.elasticsearch_url)
    yield client
    client.close()
