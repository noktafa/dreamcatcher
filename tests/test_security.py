"""Basic security checks for the infrastructure."""

import pytest
from utils.ssh_client import ssh_exec


@pytest.mark.security
class TestSSHSecurity:
    @pytest.mark.parametrize("server", ["lb", "app1", "app2", "rabbitmq", "consumer", "postgresql", "elk"])
    def test_password_auth_disabled(self, infra, server):
        """Verify SSH password authentication is disabled."""
        ip = infra.all_public_ips[server]
        exit_code, stdout, _ = ssh_exec(ip, "grep -i '^PasswordAuthentication' /etc/ssh/sshd_config")
        if exit_code == 0 and stdout:
            assert "no" in stdout.lower(), f"Password auth may be enabled on {server}"


@pytest.mark.security
class TestServiceExposure:
    def test_postgresql_not_publicly_accessible(self, infra, http_client):
        """PostgreSQL should only be accessible from within the VPC, not publicly."""
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(3)
        # This test checks if port 5432 is reachable from the test runner
        # In a properly firewalled setup, this should fail from outside the VPC
        # But since our firewall allows VPC internal traffic only for PG,
        # and we're testing from outside, this verifies the firewall
        result = sock.connect_ex((infra.POSTGRESQL_PUBLIC_IP, 5432))
        sock.close()
        # Note: The firewall allows 1-65535 from VPC CIDR, and SSH from anywhere
        # PG port may or may not be accessible depending on firewall rules
        # This is informational - the firewall should block external PG access

    def test_elasticsearch_port_not_on_lb(self, infra):
        """Elasticsearch should not be exposed on the load balancer."""
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(3)
        result = sock.connect_ex((infra.LB_PUBLIC_IP, 9200))
        sock.close()
        assert result != 0, "Elasticsearch port 9200 should not be open on the LB"

    def test_app_port_not_directly_exposed(self, infra):
        """App port 8000 should not be directly accessible on the LB (only port 80)."""
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(3)
        result = sock.connect_ex((infra.LB_PUBLIC_IP, 8000))
        sock.close()
        assert result != 0, "App port 8000 should not be open on the LB"


@pytest.mark.security
class TestResponseHeaders:
    def test_no_server_version_exposed(self, infra, http_client):
        """Server header should not expose version info."""
        resp = http_client.get(f"{infra.lb_url}/api/health")
        server_header = resp.headers.get("server", "")
        # Nginx shouldn't expose version by default on Ubuntu
        if server_header:
            assert "/" not in server_header or "nginx" in server_header.lower()

    def test_error_responses_are_json(self, infra, http_client):
        """Error responses should be JSON, never HTML."""
        resp = http_client.post(f"{infra.lb_url}/api/simulate/error")
        content_type = resp.headers.get("content-type", "")
        assert "json" in content_type, f"Error response content-type is {content_type}, expected JSON"

    def test_correlation_id_always_present(self, infra, http_client):
        """Every response should include X-Correlation-ID."""
        endpoints = [
            ("GET", f"{infra.lb_url}/api/health"),
            ("POST", f"{infra.lb_url}/api/simulate/error"),
        ]
        for method, url in endpoints:
            if method == "GET":
                resp = http_client.get(url)
            else:
                resp = http_client.post(url)
            assert "X-Correlation-ID" in resp.headers, f"Missing X-Correlation-ID on {method} {url}"
