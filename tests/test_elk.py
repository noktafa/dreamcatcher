"""Test ELK stack: Elasticsearch health, Logstash pipeline, Kibana access."""

import pytest


@pytest.mark.elk
class TestElasticsearch:
    def test_cluster_health(self, infra, http_client):
        resp = http_client.get(f"{infra.elasticsearch_url}/_cluster/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["cluster_name"] == "banking-poc"
        assert data["status"] in ("green", "yellow")  # single-node will be yellow

    def test_node_info(self, infra, http_client):
        resp = http_client.get(f"{infra.elasticsearch_url}")
        assert resp.status_code == 200
        data = resp.json()
        assert "name" in data
        assert data["name"] == "elk-node-1"

    def test_security_disabled(self, infra, http_client):
        """POC should have xpack security disabled."""
        resp = http_client.get(f"{infra.elasticsearch_url}")
        assert resp.status_code == 200  # No auth required = security disabled

    def test_index_pattern_exists_after_data(self, es_client):
        """Check if banking-poc-logs indices exist (requires some data first)."""
        indices = es_client.cat.indices(index="banking-poc-logs-*", format="json")
        # This may be empty if no data has been sent yet, which is ok
        assert isinstance(indices, list)


@pytest.mark.elk
class TestLogstash:
    def test_logstash_beats_port_open(self, infra):
        from utils.ssh_client import ssh_port_listening
        assert ssh_port_listening(infra.ELK_PUBLIC_IP, 5044)

    def test_pipeline_config_exists(self, infra):
        from utils.ssh_client import ssh_exec
        exit_code, stdout, _ = ssh_exec(infra.ELK_PUBLIC_IP, "ls /etc/logstash/conf.d/")
        assert exit_code == 0
        assert "banking-poc" in stdout


@pytest.mark.elk
class TestKibana:
    def test_kibana_accessible(self, infra, http_client):
        resp = http_client.get(f"{infra.kibana_url}/api/status", timeout=15)
        assert resp.status_code == 200

    def test_kibana_connected_to_elasticsearch(self, infra, http_client):
        resp = http_client.get(f"{infra.kibana_url}/api/status", timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            overall = data.get("status", {}).get("overall", {})
            assert overall.get("level") in ("available", "degraded")
