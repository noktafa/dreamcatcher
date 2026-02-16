"""Test Filebeat log shipping pipeline: verify logs flow from servers to Elasticsearch."""

import time

import pytest
from utils.ssh_client import ssh_exec, ssh_service_active


@pytest.mark.filebeat
class TestFilebeatService:
    @pytest.mark.parametrize("server", ["lb", "app1", "app2", "rabbitmq", "consumer", "postgresql", "elk"])
    def test_filebeat_running(self, infra, server):
        ip = infra.all_public_ips[server]
        assert ssh_service_active(ip, "filebeat"), f"Filebeat not running on {server}"

    @pytest.mark.parametrize("server", ["lb", "app1", "app2", "rabbitmq", "consumer", "postgresql", "elk"])
    def test_filebeat_config_valid(self, infra, server):
        ip = infra.all_public_ips[server]
        exit_code, _, stderr = ssh_exec(ip, "filebeat test config -c /etc/filebeat/filebeat.yml")
        assert exit_code == 0, f"Filebeat config invalid on {server}: {stderr}"

    @pytest.mark.parametrize("server", ["lb", "app1", "app2", "rabbitmq", "consumer", "postgresql", "elk"])
    def test_filebeat_output_reachable(self, infra, server):
        ip = infra.all_public_ips[server]
        exit_code, _, stderr = ssh_exec(ip, "filebeat test output -c /etc/filebeat/filebeat.yml")
        assert exit_code == 0, f"Filebeat output unreachable from {server}: {stderr}"


@pytest.mark.filebeat
class TestLogPipeline:
    def test_syslog_logs_reach_elasticsearch(self, infra, es_client, http_client):
        """Generate a syslog entry and verify it appears in Elasticsearch."""
        marker = f"DREAMCATCHER_SYSLOG_TEST_{int(time.time())}"
        ssh_exec(infra.APP1_PUBLIC_IP, f"logger '{marker}'")

        # Wait for pipeline: filebeat -> logstash -> elasticsearch
        time.sleep(15)

        result = es_client.search(
            index="banking-poc-logs-*",
            body={"query": {"match": {"message": marker}}},
        )
        total = result["hits"]["total"]["value"]
        assert total >= 1, f"Syslog marker '{marker}' not found in Elasticsearch"

    def test_app_logs_reach_elasticsearch(self, infra, http_client, es_client):
        """Hit the app API and verify the request log reaches Elasticsearch."""
        # Generate a unique correlation ID
        marker_cid = f"dreamcatcher-test-{int(time.time())}"
        http_client.get(
            f"{infra.lb_url}/api/health",
            headers={"X-Correlation-ID": marker_cid},
        )

        time.sleep(15)

        result = es_client.search(
            index="banking-poc-logs-*",
            body={"query": {"match": {"message": marker_cid}}},
        )
        # Search in nested log_data too
        if result["hits"]["total"]["value"] == 0:
            result = es_client.search(
                index="banking-poc-logs-*",
                body={"query": {"match": {"log_data.correlation_id": marker_cid}}},
            )

        assert result["hits"]["total"]["value"] >= 1, (
            f"App log with correlation_id '{marker_cid}' not found in Elasticsearch"
        )

    def test_nginx_access_logs_reach_elasticsearch(self, infra, http_client, es_client):
        """Verify nginx access logs are shipped."""
        # Send a request to generate access log
        http_client.get(f"{infra.lb_url}/api/health")
        time.sleep(15)

        result = es_client.search(
            index="banking-poc-logs-*",
            body={
                "query": {
                    "bool": {
                        "must": [{"match": {"component": "nginx_lb"}}],
                        "filter": [{"range": {"@timestamp": {"gte": "now-2m"}}}],
                    }
                }
            },
        )
        assert result["hits"]["total"]["value"] >= 1, "No nginx_lb logs found in Elasticsearch"
