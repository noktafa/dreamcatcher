import paramiko
from config import config


def ssh_exec(host: str, command: str, timeout: int = 15) -> tuple[int, str, str]:
    """Execute a command on a remote host via SSH. Returns (exit_code, stdout, stderr)."""
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    try:
        client.connect(
            hostname=host,
            username=config.SSH_USER,
            key_filename=config.SSH_KEY_PATH,
            timeout=timeout,
        )
        stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
        exit_code = stdout.channel.recv_exit_status()
        return exit_code, stdout.read().decode().strip(), stderr.read().decode().strip()
    finally:
        client.close()


def ssh_is_reachable(host: str, timeout: int = 10) -> bool:
    """Check if a host is reachable via SSH."""
    try:
        exit_code, _, _ = ssh_exec(host, "echo ok", timeout=timeout)
        return exit_code == 0
    except Exception:
        return False


def ssh_service_active(host: str, service_name: str) -> bool:
    """Check if a systemd service is active on a remote host."""
    exit_code, stdout, _ = ssh_exec(host, f"systemctl is-active {service_name}")
    return exit_code == 0 and stdout == "active"


def ssh_port_listening(host: str, port: int) -> bool:
    """Check if a port is listening on a remote host."""
    exit_code, _, _ = ssh_exec(host, f"ss -tlnp | grep -q ':{port} '")
    return exit_code == 0
