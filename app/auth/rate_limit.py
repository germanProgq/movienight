"""Ограничение числа запросов с одного адреса."""

import time
from collections import deque


class RateLimiter:
    """Помнит время последних запросов каждого адреса и считает их за минуту."""

    WINDOW_SECONDS = 60

    # shortcut: счётчики живут в памяти одного процесса, для нескольких серверов понадобится Redis
    def __init__(self, limit):
        self.limit = limit
        self._requests = {}

    def seconds_to_wait(self, address):
        """Возвращает 0, если запрос разрешён, иначе число секунд до следующей попытки."""
        now = time.monotonic()
        self._forget_old(now)
        times = self._requests.setdefault(address, deque())
        if len(times) >= self.limit:
            return int(times[0] + self.WINDOW_SECONDS - now) + 1
        times.append(now)
        return 0

    def _forget_old(self, now):
        for address, times in list(self._requests.items()):
            while times and now - times[0] > self.WINDOW_SECONDS:
                times.popleft()
            if not times:
                del self._requests[address]
