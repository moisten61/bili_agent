import asyncio
import time
from functools import wraps


def async_rate_limiter(max_qps: float, max_concurrent: int):
    semaphore = asyncio.Semaphore(max_concurrent)
    last_call = 0.0
    lock = asyncio.Lock()

    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            nonlocal last_call
            async with semaphore:
                async with lock:
                    now = time.monotonic()
                    min_interval = 1 / max_qps
                    wait = min_interval - (now - last_call)
                    if wait > 0:
                        await asyncio.sleep(wait)
                    last_call = time.monotonic()
                return await func(*args, **kwargs)

        return wrapper

    return decorator
