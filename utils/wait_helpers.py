import asyncio
import time
from typing import Callable

from tenacity import retry, stop_after_attempt, wait_exponential


def wait_until(
    condition: Callable[[], bool],
    timeout: float = 30.0,
    interval: float = 1.0,
    description: str = "condition",
) -> bool:
    """Block until condition() returns True or timeout is reached."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if condition():
                return True
        except Exception:
            pass
        time.sleep(interval)
    raise TimeoutError(f"Timed out waiting for {description} after {timeout}s")


async def async_wait_until(
    condition: Callable,
    timeout: float = 30.0,
    interval: float = 1.0,
    description: str = "condition",
) -> bool:
    """Async version of wait_until."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            result = condition()
            if asyncio.iscoroutine(result):
                result = await result
            if result:
                return True
        except Exception:
            pass
        await asyncio.sleep(interval)
    raise TimeoutError(f"Timed out waiting for {description} after {timeout}s")


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10))
def retry_call(func: Callable, *args, **kwargs):
    """Call a function with retry logic."""
    return func(*args, **kwargs)
