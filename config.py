import os


class InfraConfig:
    """Configuration loaded from environment or terraform outputs."""

    # Public IPs — set these from terraform output or env vars
    LB_PUBLIC_IP: str = os.getenv("LB_PUBLIC_IP", "")
    APP1_PUBLIC_IP: str = os.getenv("APP1_PUBLIC_IP", "")
    APP2_PUBLIC_IP: str = os.getenv("APP2_PUBLIC_IP", "")
    RABBITMQ_PUBLIC_IP: str = os.getenv("RABBITMQ_PUBLIC_IP", "")
    CONSUMER_PUBLIC_IP: str = os.getenv("CONSUMER_PUBLIC_IP", "")
    POSTGRESQL_PUBLIC_IP: str = os.getenv("POSTGRESQL_PUBLIC_IP", "")
    ELK_PUBLIC_IP: str = os.getenv("ELK_PUBLIC_IP", "")

    # Private IPs (VPC internal)
    APP1_PRIVATE_IP: str = os.getenv("APP1_PRIVATE_IP", "")
    APP2_PRIVATE_IP: str = os.getenv("APP2_PRIVATE_IP", "")
    RABBITMQ_PRIVATE_IP: str = os.getenv("RABBITMQ_PRIVATE_IP", "")
    CONSUMER_PRIVATE_IP: str = os.getenv("CONSUMER_PRIVATE_IP", "")
    POSTGRESQL_PRIVATE_IP: str = os.getenv("POSTGRESQL_PRIVATE_IP", "")
    ELK_PRIVATE_IP: str = os.getenv("ELK_PRIVATE_IP", "")

    # Service URLs
    @property
    def lb_url(self) -> str:
        return f"http://{self.LB_PUBLIC_IP}"

    @property
    def llm_url(self) -> str:
        return f"http://{self.ELK_PUBLIC_IP}:8080"

    @property
    def kibana_url(self) -> str:
        return f"http://{self.ELK_PUBLIC_IP}:5601"

    @property
    def rabbitmq_mgmt_url(self) -> str:
        return f"http://{self.RABBITMQ_PUBLIC_IP}:15672"

    @property
    def elasticsearch_url(self) -> str:
        return f"http://{self.ELK_PUBLIC_IP}:9200"

    # Credentials
    RABBITMQ_USER: str = os.getenv("RABBITMQ_USER", "app_user")
    RABBITMQ_PASS: str = os.getenv("RABBITMQ_PASS", "poc_secret_2025")
    RABBITMQ_VHOST: str = os.getenv("RABBITMQ_VHOST", "/banking_poc")

    PG_DB: str = os.getenv("PG_DB", "banking_poc")
    PG_USER: str = os.getenv("PG_USER", "app_user")
    PG_PASS: str = os.getenv("PG_PASS", "poc_db_secret_2025")

    # SSH
    SSH_USER: str = os.getenv("SSH_USER", "root")
    SSH_KEY_PATH: str = os.getenv("SSH_KEY_PATH", os.path.expanduser("~/.ssh/id_rsa"))

    # All server IPs for iteration
    @property
    def all_public_ips(self) -> dict[str, str]:
        return {
            "lb": self.LB_PUBLIC_IP,
            "app1": self.APP1_PUBLIC_IP,
            "app2": self.APP2_PUBLIC_IP,
            "rabbitmq": self.RABBITMQ_PUBLIC_IP,
            "consumer": self.CONSUMER_PUBLIC_IP,
            "postgresql": self.POSTGRESQL_PUBLIC_IP,
            "elk": self.ELK_PUBLIC_IP,
        }

    @classmethod
    def from_terraform_output(cls, tf_output: dict) -> "InfraConfig":
        """Build config from terraform output -json droplet_ips."""
        cfg = cls()
        mapping = {
            "lb": ("LB_PUBLIC_IP", None),
            "app1": ("APP1_PUBLIC_IP", "APP1_PRIVATE_IP"),
            "app2": ("APP2_PUBLIC_IP", "APP2_PRIVATE_IP"),
            "rabbitmq": ("RABBITMQ_PUBLIC_IP", "RABBITMQ_PRIVATE_IP"),
            "consumer": ("CONSUMER_PUBLIC_IP", "CONSUMER_PRIVATE_IP"),
            "postgresql": ("POSTGRESQL_PUBLIC_IP", "POSTGRESQL_PRIVATE_IP"),
            "elk": ("ELK_PUBLIC_IP", "ELK_PRIVATE_IP"),
        }
        for key, (pub_attr, priv_attr) in mapping.items():
            if key in tf_output:
                setattr(cfg, pub_attr, tf_output[key]["public_ip"])
                if priv_attr:
                    setattr(cfg, priv_attr, tf_output[key]["private_ip"])
        return cfg


config = InfraConfig()
