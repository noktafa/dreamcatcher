"""Test that all 7 servers are reachable and have basic services running."""

import pytest
from utils.ssh_client import ssh_exec, ssh_is_reachable, ssh_port_listening, ssh_service_active


@pytest.mark.infrastructure
class TestServerReachability:
    """Verify SSH access to all 7 droplets."""

    @pytest.mark.parametrize("server", ["lb", "app1", "app2", "rabbitmq", "consumer", "postgresql", "elk"])
    def test_ssh_reachable(self, infra, server):
        ip = infra.all_public_ips[server]
        assert ssh_is_reachable(ip), f"Server {server} ({ip}) is not reachable via SSH"

    @pytest.mark.parametrize("server", ["lb", "app1", "app2", "rabbitmq", "consumer", "postgresql", "elk"])
    def test_hostname_resolves(self, infra, server):
        ip = infra.all_public_ips[server]
        exit_code, stdout, _ = ssh_exec(ip, "hostname")
        assert exit_code == 0
        assert len(stdout) > 0, f"Server {server} has no hostname"

    @pytest.mark.parametrize("server", ["lb", "app1", "app2", "rabbitmq", "consumer", "postgresql", "elk"])
    def test_python3_installed(self, infra, server):
        ip = infra.all_public_ips[server]
        exit_code, stdout, _ = ssh_exec(ip, "python3 --version")
        assert exit_code == 0
        assert "Python 3" in stdout


@pytest.mark.infrastructure
class TestVPCConnectivity:
    """Verify VPC private network between servers."""

    def test_app1_can_ping_rabbitmq(self, infra):
        exit_code, _, _ = ssh_exec(infra.APP1_PUBLIC_IP, f"ping -c 1 -W 2 {infra.RABBITMQ_PRIVATE_IP}")
        assert exit_code == 0, "App1 cannot reach RabbitMQ over VPC"

    def test_app1_can_ping_postgresql(self, infra):
        exit_code, _, _ = ssh_exec(infra.APP1_PUBLIC_IP, f"ping -c 1 -W 2 {infra.POSTGRESQL_PRIVATE_IP}")
        assert exit_code == 0, "App1 cannot reach PostgreSQL over VPC"

    def test_consumer_can_ping_rabbitmq(self, infra):
        exit_code, _, _ = ssh_exec(infra.CONSUMER_PUBLIC_IP, f"ping -c 1 -W 2 {infra.RABBITMQ_PRIVATE_IP}")
        assert exit_code == 0, "Consumer cannot reach RabbitMQ over VPC"

    def test_consumer_can_ping_postgresql(self, infra):
        exit_code, _, _ = ssh_exec(infra.CONSUMER_PUBLIC_IP, f"ping -c 1 -W 2 {infra.POSTGRESQL_PRIVATE_IP}")
        assert exit_code == 0, "Consumer cannot reach PostgreSQL over VPC"

    def test_all_servers_can_ping_elk(self, infra):
        for name in ["app1", "app2", "consumer"]:
            ip = infra.all_public_ips[name]
            exit_code, _, _ = ssh_exec(ip, f"ping -c 1 -W 2 {infra.ELK_PRIVATE_IP}")
            assert exit_code == 0, f"{name} cannot reach ELK over VPC"


@pytest.mark.infrastructure
class TestServicePorts:
    """Verify expected ports are listening on each server."""

    def test_lb_port_80(self, infra):
        assert ssh_port_listening(infra.LB_PUBLIC_IP, 80), "Nginx not listening on port 80"

    def test_app1_port_8000(self, infra):
        assert ssh_port_listening(infra.APP1_PUBLIC_IP, 8000), "App1 uvicorn not listening on port 8000"

    def test_app2_port_8000(self, infra):
        assert ssh_port_listening(infra.APP2_PUBLIC_IP, 8000), "App2 uvicorn not listening on port 8000"

    def test_rabbitmq_port_5672(self, infra):
        assert ssh_port_listening(infra.RABBITMQ_PUBLIC_IP, 5672), "RabbitMQ not listening on port 5672"

    def test_rabbitmq_mgmt_port_15672(self, infra):
        assert ssh_port_listening(infra.RABBITMQ_PUBLIC_IP, 15672), "RabbitMQ mgmt not listening on port 15672"

    def test_postgresql_port_5432(self, infra):
        assert ssh_port_listening(infra.POSTGRESQL_PUBLIC_IP, 5432), "PostgreSQL not listening on port 5432"

    def test_elasticsearch_port_9200(self, infra):
        assert ssh_port_listening(infra.ELK_PUBLIC_IP, 9200), "Elasticsearch not listening on port 9200"

    def test_logstash_port_5044(self, infra):
        assert ssh_port_listening(infra.ELK_PUBLIC_IP, 5044), "Logstash beats not listening on port 5044"

    def test_kibana_port_5601(self, infra):
        assert ssh_port_listening(infra.ELK_PUBLIC_IP, 5601), "Kibana not listening on port 5601"

    def test_llm_service_port_8080(self, infra):
        assert ssh_port_listening(infra.ELK_PUBLIC_IP, 8080), "LLM service not listening on port 8080"


@pytest.mark.infrastructure
class TestSystemdServices:
    """Verify systemd services are active."""

    def test_nginx_on_lb(self, infra):
        assert ssh_service_active(infra.LB_PUBLIC_IP, "nginx")

    def test_nginx_on_app1(self, infra):
        assert ssh_service_active(infra.APP1_PUBLIC_IP, "nginx")

    def test_app_service_on_app1(self, infra):
        assert ssh_service_active(infra.APP1_PUBLIC_IP, "app")

    def test_app_service_on_app2(self, infra):
        assert ssh_service_active(infra.APP2_PUBLIC_IP, "app")

    def test_rabbitmq_service(self, infra):
        assert ssh_service_active(infra.RABBITMQ_PUBLIC_IP, "rabbitmq-server")

    def test_consumer_service(self, infra):
        assert ssh_service_active(infra.CONSUMER_PUBLIC_IP, "consumer")

    def test_postgresql_service(self, infra):
        assert ssh_service_active(infra.POSTGRESQL_PUBLIC_IP, "postgresql")

    def test_elasticsearch_service(self, infra):
        assert ssh_service_active(infra.ELK_PUBLIC_IP, "elasticsearch")

    def test_logstash_service(self, infra):
        assert ssh_service_active(infra.ELK_PUBLIC_IP, "logstash")

    def test_kibana_service(self, infra):
        assert ssh_service_active(infra.ELK_PUBLIC_IP, "kibana")

    def test_llm_service(self, infra):
        assert ssh_service_active(infra.ELK_PUBLIC_IP, "llm_service")

    @pytest.mark.parametrize("server", ["lb", "app1", "app2", "rabbitmq", "consumer", "postgresql", "elk"])
    def test_filebeat_on_all(self, infra, server):
        ip = infra.all_public_ips[server]
        assert ssh_service_active(ip, "filebeat"), f"Filebeat not active on {server}"
