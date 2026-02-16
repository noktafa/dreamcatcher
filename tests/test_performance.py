"""Performance and load tests with pass/fail thresholds."""

import asyncio
import random
import time

import httpx
import pytest
from utils.data_generators import random_order


@pytest.mark.performance
class TestResponseTimes:
    def test_health_endpoint_under_500ms(self, infra, http_client):
        """Health check should respond within 500ms."""
        times = []
        for _ in range(10):
            start = time.perf_counter()
            resp = http_client.get(f"{infra.lb_url}/api/health")
            elapsed = (time.perf_counter() - start) * 1000
            times.append(elapsed)
            assert resp.status_code == 200

        avg = sum(times) / len(times)
        assert avg < 500, f"Average health response time {avg:.0f}ms exceeds 500ms threshold"

    def test_order_creation_under_2s(self, infra, http_client):
        """Order creation (including RMQ publish) should respond within 2 seconds."""
        times = []
        for _ in range(10):
            start = time.perf_counter()
            resp = http_client.post(f"{infra.lb_url}/api/orders", json=random_order())
            elapsed = (time.perf_counter() - start) * 1000
            times.append(elapsed)
            assert resp.status_code == 202

        avg = sum(times) / len(times)
        assert avg < 2000, f"Average order creation time {avg:.0f}ms exceeds 2000ms threshold"


@pytest.mark.performance
class TestConcurrentLoad:
    @pytest.mark.timeout(120)
    @pytest.mark.asyncio
    async def test_50_concurrent_orders(self, infra):
        """50 concurrent orders should all succeed with acceptable response times."""
        semaphore = asyncio.Semaphore(10)
        results = []

        async def send_order(client, i):
            async with semaphore:
                start = time.perf_counter()
                resp = await client.post(
                    f"{infra.lb_url}/api/orders",
                    json=random_order(),
                )
                elapsed = (time.perf_counter() - start) * 1000
                return {"status": resp.status_code, "duration_ms": elapsed}

        async with httpx.AsyncClient(timeout=30.0) as client:
            tasks = [send_order(client, i) for i in range(50)]
            results = await asyncio.gather(*tasks)

        successful = [r for r in results if r["status"] == 202]
        durations = sorted([r["duration_ms"] for r in results])

        assert len(successful) >= 45, f"Only {len(successful)}/50 orders succeeded"

        p95 = durations[int(len(durations) * 0.95)]
        assert p95 < 5000, f"P95 response time {p95:.0f}ms exceeds 5000ms threshold"

    @pytest.mark.timeout(180)
    @pytest.mark.asyncio
    async def test_100_orders_throughput(self, infra):
        """100 orders should complete within reasonable time."""
        semaphore = asyncio.Semaphore(20)
        success_count = 0

        async def send_order(client):
            nonlocal success_count
            async with semaphore:
                resp = await client.post(
                    f"{infra.lb_url}/api/orders",
                    json=random_order(),
                )
                if resp.status_code == 202:
                    success_count += 1

        start = time.perf_counter()
        async with httpx.AsyncClient(timeout=30.0) as client:
            tasks = [send_order(client) for _ in range(100)]
            await asyncio.gather(*tasks)
        total_time = time.perf_counter() - start

        rps = 100 / total_time
        assert success_count >= 90, f"Only {success_count}/100 orders succeeded"
        assert rps > 5, f"Throughput {rps:.1f} req/s below 5 req/s minimum"


@pytest.mark.performance
class TestProcessingLatency:
    def test_order_processed_within_10_seconds(self, infra, http_client):
        """An order should be processed (in DB) within 10 seconds."""
        resp = http_client.post(f"{infra.lb_url}/api/orders", json=random_order())
        assert resp.status_code == 202
        cid = resp.json()["correlation_id"]

        start = time.time()
        for _ in range(20):
            time.sleep(0.5)
            resp = http_client.get(f"{infra.lb_url}/api/orders/{cid}")
            if resp.status_code == 200:
                latency = time.time() - start
                assert latency < 10, f"Processing latency {latency:.1f}s exceeds 10s threshold"
                return

        pytest.fail(f"Order {cid} not processed within 10 seconds")
