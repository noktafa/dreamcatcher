<p align="center">
  <img src="assets/logo.svg" alt="dreamcatcher" width="600"/>
</p>

<p align="center">
  End-to-end test suite for the <a href="https://github.com/noktafa/dreamer">dreamer</a> banking POC infrastructure on DigitalOcean.
</p>

## What It Tests

| Test Module | Markers | What It Validates |
|---|---|---|
| `test_infrastructure` | `infrastructure` | SSH access, VPC connectivity, ports, systemd services, Filebeat on all 7 servers |
| `test_nginx_lb` | `nginx` | Health endpoint, round-robin distribution, header forwarding |
| `test_app_api` | `app` | Order CRUD, validation (422s), health check, simulation endpoints |
| `test_rabbitmq` | `rabbitmq` | Connection, exchange/queue topology, DLX config, management API, vhost/permissions |
| `test_consumer` | `consumer` | Message processing, DB writes, systemd service, JSON log format |
| `test_postgresql` | `postgresql` | Connectivity, schema (tables, columns, indexes), pg_hba config |
| `test_elk` | `elk` | ES cluster health, Logstash pipeline, Kibana status |
| `test_filebeat` | `filebeat` | Service running, config valid, output reachable, logs reaching ES |
| `test_llm_service` | `llm` | Health, `/api/ask` analysis, `/api/summary`, input validation |
| `test_e2e_order_flow` | `e2e` | Full order lifecycle: HTTP → RabbitMQ → Consumer → PostgreSQL → query |
| `test_correlation_id` | `correlation` | CID in headers, response body, database, app logs, consumer logs |
| `test_dead_letter` | `deadletter` | DLQ existence, message count, dead_letters table |
| `test_error_handling` | `errors` | Error simulation, input validation, graceful degradation |
| `test_performance` | `performance` | Response time thresholds, concurrent load (50/100 orders), processing latency |
| `test_security` | `security` | SSH password auth, port exposure, response headers, JSON errors |

## Quick Start

### 1. Set environment variables

```bash
# From terraform output
export LB_PUBLIC_IP="..."
export APP1_PUBLIC_IP="..."
export APP2_PUBLIC_IP="..."
export RABBITMQ_PUBLIC_IP="..."
export CONSUMER_PUBLIC_IP="..."
export POSTGRESQL_PUBLIC_IP="..."
export ELK_PUBLIC_IP="..."

# Private IPs (for VPC tests)
export APP1_PRIVATE_IP="..."
export APP2_PRIVATE_IP="..."
export RABBITMQ_PRIVATE_IP="..."
export CONSUMER_PRIVATE_IP="..."
export POSTGRESQL_PRIVATE_IP="..."
export ELK_PRIVATE_IP="..."

# SSH key path
export SSH_KEY_PATH="~/.ssh/id_rsa"
```

### 2. Or auto-load from Terraform

```bash
pytest --terraform-dir=/path/to/dreamer/terraform
```

### 3. Install and run

```bash
pip install -r requirements.txt

# Run all tests
pytest

# Run specific test categories
pytest -m infrastructure     # Server reachability only
pytest -m "app or nginx"     # App + LB tests
pytest -m e2e                # End-to-end flows
pytest -m performance        # Load tests
pytest -m security           # Security checks

# Generate HTML report
pytest --html=reports/report.html --self-contained-html
```

## Test Architecture

```
dreamcatcher/
├── config.py                 # Infrastructure config (IPs, credentials)
├── pytest.ini                # Markers, timeouts, test paths
├── requirements.txt
├── utils/
│   ├── ssh_client.py         # SSH into servers for validation
│   ├── wait_helpers.py       # Retry/wait utilities
│   └── data_generators.py    # Test data factories
├── tests/
│   ├── conftest.py           # Shared fixtures (HTTP client, DB, RMQ, ES)
│   ├── test_infrastructure.py
│   ├── test_nginx_lb.py
│   ├── test_app_api.py
│   ├── test_rabbitmq.py
│   ├── test_consumer.py
│   ├── test_postgresql.py
│   ├── test_elk.py
│   ├── test_filebeat.py
│   ├── test_llm_service.py
│   ├── test_e2e_order_flow.py
│   ├── test_correlation_id.py
│   ├── test_dead_letter.py
│   ├── test_error_handling.py
│   ├── test_performance.py
│   └── test_security.py
└── reports/                  # HTML test reports
```

## Test Execution Order

Recommended order for first-time validation:

```bash
# 1. Can we reach the servers?
pytest -m infrastructure

# 2. Are the services healthy?
pytest -m "nginx or rabbitmq or postgresql or elk"

# 3. Does the app work?
pytest -m "app or consumer"

# 4. Does the full pipeline work?
pytest -m "e2e or correlation or filebeat"

# 5. Edge cases
pytest -m "errors or deadletter or security"

# 6. Can it handle load?
pytest -m performance
```
