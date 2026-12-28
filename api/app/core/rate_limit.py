"""Limitador de taxa em memória (janela deslizante), por processo.

Serve como primeira barreira contra força bruta e abuso de chaves de API. O estado
vive na memória do processo: com mais de uma instância ou worker da API, cada um
conta em separado (o limite efetivo é multiplicado pelo número de processos) e o
estado some a cada reinício. Para vários processos, troque o armazenamento por
Redis ou Postgres mantendo a mesma interface.
"""

import time
from collections import OrderedDict, deque
from dataclasses import dataclass
from threading import Lock


@dataclass(frozen=True, slots=True)
class RateDecision:
    allowed: bool
    count: int
    limit: int
    retry_after_seconds: int


class SlidingWindowLimiter:
    """Conta eventos por chave em uma janela deslizante, com memória limitada."""

    def __init__(self, *, max_keys: int = 20_000) -> None:
        self._events: OrderedDict[str, deque[float]] = OrderedDict()
        self._max_keys = max_keys
        self._lock = Lock()

    def _prune(self, bucket: deque[float], *, window_seconds: float, now: float) -> None:
        threshold = now - window_seconds
        while bucket and bucket[0] <= threshold:
            bucket.popleft()

    def _decision(
        self,
        bucket: deque[float],
        *,
        limit: int,
        window_seconds: float,
        now: float,
        count: int,
    ) -> RateDecision:
        allowed = count <= limit
        retry_after = 0
        if not allowed and bucket:
            retry_after = max(1, int(bucket[0] + window_seconds - now) + 1)
        return RateDecision(
            allowed=allowed,
            count=count,
            limit=limit,
            retry_after_seconds=retry_after,
        )

    def hit(
        self,
        key: str,
        *,
        limit: int,
        window_seconds: float,
        now: float | None = None,
    ) -> RateDecision:
        """Registra um evento e informa se ele cabe no limite.

        `limit <= 0` desliga o limite (sempre permitido, nada é registrado).
        """
        if limit <= 0:
            return RateDecision(allowed=True, count=0, limit=limit, retry_after_seconds=0)
        current = time.monotonic() if now is None else now
        with self._lock:
            bucket = self._events.get(key)
            if bucket is None:
                bucket = deque()
                self._events[key] = bucket
                while len(self._events) > self._max_keys:
                    self._events.popitem(last=False)
            else:
                self._events.move_to_end(key)
            self._prune(bucket, window_seconds=window_seconds, now=current)
            # Só os eventos aceitos são guardados (no máximo `limit` por chave): uma
            # tentativa negada não prolonga o bloqueio nem deixa um cliente abusivo
            # inflar a memória.
            if len(bucket) < limit:
                bucket.append(current)
                count = len(bucket)
            else:
                count = limit + 1
            return self._decision(
                bucket,
                limit=limit,
                window_seconds=window_seconds,
                now=current,
                count=count,
            )

    def peek(
        self,
        key: str,
        *,
        limit: int,
        window_seconds: float,
        now: float | None = None,
    ) -> RateDecision:
        """Consulta o estado sem registrar evento (bloqueado quando count >= limit)."""
        if limit <= 0:
            return RateDecision(allowed=True, count=0, limit=limit, retry_after_seconds=0)
        current = time.monotonic() if now is None else now
        with self._lock:
            bucket = self._events.get(key)
            if bucket is None:
                return RateDecision(allowed=True, count=0, limit=limit, retry_after_seconds=0)
            self._prune(bucket, window_seconds=window_seconds, now=current)
            count = len(bucket)
            allowed = count < limit
            retry_after = 0
            if not allowed and bucket:
                retry_after = max(1, int(bucket[0] + window_seconds - current) + 1)
            return RateDecision(
                allowed=allowed,
                count=count,
                limit=limit,
                retry_after_seconds=retry_after,
            )

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._events.clear()
            else:
                self._events.pop(key, None)


# Instâncias por finalidade, para que um tipo de evento não consuma o limite do outro.
api_key_limiter = SlidingWindowLimiter()
login_failure_limiter = SlidingWindowLimiter()
password_reset_limiter = SlidingWindowLimiter()
anomaly_throttle = SlidingWindowLimiter()
# O cadastro tem instância própria: uma rajada de cadastros com e-mails inéditos não
# pode expulsar da memória (LRU) os bloqueios de login guardados em login_failure_limiter.
register_limiter = SlidingWindowLimiter()
exam_start_limiter = SlidingWindowLimiter()
application_create_limiter = SlidingWindowLimiter()
qr_checkin_failure_limiter = SlidingWindowLimiter()
document_upload_limiter = SlidingWindowLimiter()
forum_post_limiter = SlidingWindowLimiter()


def reset_all_limiters() -> None:
    """Zera todos os contadores (usado em testes)."""
    for limiter in (
        api_key_limiter,
        login_failure_limiter,
        password_reset_limiter,
        anomaly_throttle,
        register_limiter,
        exam_start_limiter,
        application_create_limiter,
        qr_checkin_failure_limiter,
        document_upload_limiter,
        forum_post_limiter,
    ):
        limiter.reset()
